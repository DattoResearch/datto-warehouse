"""Build buyer-facing companion files for every Datto pack (Lane A: A1 + A2 + A3).

NOTE: this file is versioned here and mirrored in `datto-factory/`. Run it with
`DATTO_FACTORY="/path/to/datto-factory" python tools/build_companions.py`.

For each product in `datto-factory/products/*` this writes and uploads to the
`datto-datasets` R2 bucket, next to `<slug>.parquet`:

    <slug>.manifest.json      machine-readable contract (rows, splits, sha256, revision, schema)
    <slug>.checksums.json     SHA-256 of the shipped file (what "verified" actually means)
    <slug>.README_SCHEMA.md   human schema card (types, nullability, coordinate contract)
    <slug>.load_sample.py     15-line loader a buyer can run immediately
    <slug>.preview_rows.json  20 real rows (thumbnail + annotations) for the no-login preview

It also writes local copies of the preview rows for the UI
(`web-repo/data/preview_rows/<slug>.json`) and keeps `.companions_cache.json`
so a re-run does not stream gigabytes again.

Usage
-----
    .venv/bin/python build_companions.py                # everything
    .venv/bin/python build_companions.py --only 001     # one pack (slug prefix)
    .venv/bin/python build_companions.py --skip-hash    # manifests/previews only
    .venv/bin/python build_companions.py --dry-run
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import os
import pathlib
import sys
import tempfile
from typing import Any

import boto3
from botocore.config import Config
from PIL import Image
from dotenv import load_dotenv

FACTORY = pathlib.Path(os.environ.get("DATTO_FACTORY", str(pathlib.Path(__file__).resolve().parent)))
WEB = FACTORY / "web-repo"
if not WEB.exists():
    WEB = pathlib.Path("/home/reganda-ro-valdora/Project Cashflow 2/Web Design/datto-warehouse")
PRODUCTS = FACTORY / "products"
CACHE_PATH = FACTORY / ".companions_cache.json"
BUCKET = "datto-datasets"
SCHEMA_VERSION = "1.0"

load_dotenv(FACTORY / ".env")

COLUMNS: list[tuple[str, str, str]] = [
    ("sample_id", "string", "stable unique row id"),
    ("dataset_slug", "string", "pack slug this row belongs to"),
    ("source_url", "string", "public origin of the page / image / render"),
    ("license", "string", "source license (CC0/PD/CC-BY/MIT/…)"),
    ("attribution", "string", "attribution text kept from the source"),
    ("kind", "string", "`ui` | `image` | `doc`"),
    ("image_webp", "binary", "WebP image bytes (longest edge <= 1024 px)"),
    ("width", "int32", "image width in pixels"),
    ("height", "int32", "image height in pixels"),
    ("image_sha256", "string", "sha256 of image_webp (dedupe key)"),
    ("annotation_count", "int32", "number of annotations in this row"),
    ("annotations_json", "string", "JSON list of annotations (bbox_1000, point_1000, instruction, …)"),
    ("caption", "string", "short factual caption in natural language"),
    ("task", "string", "natural-language task instruction for the row"),
    ("meta_json", "string", "task metadata (structured_extraction, qa_pairs, taxonomy, …)"),
    ("split", "string", "train / val / test (group-safe)"),
    ("vlm_messages_json", "string", "ready-to-use VLM turns using <point>[[x,y]]</point> <box>[[x1,y1,x2,y2]]</box>"),
]

TASK_TYPES = {
    "web-ui-grounding-core": "gui_grounding",
    "cookie-consent-modal-traps": "gui_grounding",
    "enterprise-saas-form-flows": "gui_grounding",
    "devtools-terminal-ide-grounding": "gui_grounding",
    "mobile-app-screen-icon-grounding": "gui_grounding",
    "code-diff-syntax-highlighting-vision": "gui_grounding",
    "open-document-layout-tables": "document_parsing",
    "invoice-receipt-document-parsing": "document_parsing",
    "medical-lab-prescription-document-ocr": "document_parsing",
    "scientific-diagram-flowchart-parsing": "diagram_parsing",
    "chart-plot-visual-qa-core": "chart_qa",
}
PHOTO_SLUGS = {
    "botanical-agricultural-leaf-vision",
    "retail-shelf-packaging-ocr",
    "architectural-floorplan-blueprint-cv",
    "traffic-road-sign-urban-vision",
    "industrial-gauge-meter-telemetry-cv",
    "satellite-aerial-landuse-urban-grid",
}


# --------------------------------------------------------------------------- utils
def iso_revision(when: dt.date | None = None) -> str:
    year, week, _ = (when or dt.date.today()).isocalendar()
    return f"{year}-W{week:02d}"


def s3_client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["R2_ENDPOINT"],
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
        config=Config(retries={"max_attempts": 5, "mode": "standard"}),
    )


def load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text())
        except Exception:
            return {}
    return {}


def save_cache(cache: dict) -> None:
    CACHE_PATH.write_text(json.dumps(cache, indent=1, sort_keys=True))


def head(s3, key: str) -> dict:
    return s3.head_object(Bucket=BUCKET, Key=key)


def stream_sha256(s3, key: str, expected_size: int, label: str) -> str:
    digest = hashlib.sha256()
    body = s3.get_object(Bucket=BUCKET, Key=key)["Body"]
    read = 0
    while True:
        chunk = body.read(8 * 1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
        read += len(chunk)
        if read % (256 * 1024 * 1024) < 8 * 1024 * 1024:
            print(f"    … hashed {read / 1e6:,.0f}/{expected_size / 1e6:,.0f} MB", flush=True)
    if read != expected_size:
        raise RuntimeError(f"{key}: hashed {read} bytes but HEAD says {expected_size}")
    return digest.hexdigest()


def product_meta(folder: pathlib.Path) -> dict | None:
    cfg_p, st_p = folder / "config.json", folder / "state.json"
    if not (cfg_p.exists() and st_p.exists()):
        return None
    cfg = json.loads(cfg_p.read_text())
    state = json.loads(st_p.read_text())
    metrics = state.get("metrics") or {}
    if not metrics.get("full_rows"):
        return None
    slug = cfg["slug"]
    return {
        "slug": slug,
        "title": cfg.get("title", slug),
        "price_usd": cfg.get("price_usd"),
        "rows": int(metrics["full_rows"]),
        "annotations": int(metrics.get("annotated_items") or 0),
        "bytes": int(metrics.get("full_bytes") or 0),
        "splits": metrics.get("splits") or {},
        "license": cfg.get("license", "CC-BY-4.0"),
        "hf_repo": cfg.get("hf_repo_suffix", f"{slug}-sample"),
        "quality_pass": bool(metrics.get("quality_pass")),
        "profile": cfg.get("profile", "core"),
        "columns": cfg.get("columns"),
        "schema_version": cfg.get("schema_version", SCHEMA_VERSION),
        "task_type": cfg.get("task_type"),
        "coordinate_system": cfg.get("coordinate_system"),
        "region_annotations": cfg.get("region_annotations"),
        "pillar": cfg.get("pillar"),
    }


def _manifest_columns(meta: dict) -> list[tuple[str, str, str]]:
    cols = meta.get("columns")
    if cols and isinstance(cols[0], dict):
        return [(c["name"], c.get("type", "string"), c.get("description", "")) for c in cols]
    return cols or COLUMNS


def build_manifest(meta: dict, sha256: str, revision: str, r2_size: int) -> dict:
    slug = meta["slug"]
    photo = slug in PHOTO_SLUGS
    columns = _manifest_columns(meta)
    return {
        "slug": slug,
        "title": meta["title"],
        "revision": revision,
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "schema_version": meta.get("schema_version") or SCHEMA_VERSION,
        "task_type": meta.get("task_type") or TASK_TYPES.get(slug, "image_classification + vlm_captioning" if photo else "computer_vision"),
        "rows": meta["rows"],
        "annotations": meta["annotations"],
        "splits": meta["splits"],
        "bytes": r2_size,
        "sha256": sha256,
        "r2_key": f"{slug}.parquet",
        "coordinate_system": meta.get("coordinate_system") or "0-1000 normalized, origin top-left",
        "region_annotations": meta.get("region_annotations") or ("none" if photo else "bbox_1000 + point_1000"),
        "price_usd": meta["price_usd"],
        "license_summary": meta["license"],
        "quality": {"pass": meta["quality_pass"], "checks": ["non-empty", "unique sample_id", "bbox in range", "split coverage"]},
        "columns": [{"name": n, "type": t, "description": d} for n, t, d in columns],
        "hf_repo_id": meta["hf_repo"],
        "sample": {
            "hf_repo": f"https://huggingface.co/datasets/DattoResearch/{meta['hf_repo']}",
            "rows": 100,
            "file": "sample-train.parquet",
        },
        "companions": {
            "manifest": f"{slug}.manifest.json",
            "checksums": f"{slug}.checksums.json",
            "schema_card": f"{slug}.README_SCHEMA.md",
            "loader": f"{slug}.load_sample.py",
            "preview_rows": f"{slug}.preview_rows.json",
        },
    }


def build_checksums(manifest: dict) -> dict:
    return {
        "slug": manifest["slug"],
        "revision": manifest["revision"],
        "algorithm": "sha256",
        "verified_at": manifest["generated_at"],
        "files": [
            {
                "name": manifest["r2_key"],
                "bytes": manifest["bytes"],
                "sha256": manifest["sha256"],
            }
        ],
        "how_to_verify": "sha256sum " + manifest["r2_key"] + "  # must equal files[0].sha256",
    }


def render_schema_card(m: dict) -> str:
    split_lines = "\n".join(
        f"| `{k}` | {v:,} | {(v / m['rows'] * 100 if m['rows'] else 0):.1f}% |" for k, v in sorted(m["splits"].items())
    ) or "| — | — | — |"
    col_lines = "\n".join(f"| `{c['name']}` | {c['type']} | {c['description']} |" for c in m["columns"])
    photo_note = (
        "This pack ships **no bounding boxes**: the source provides no region ground truth, so none is invented. "
        "`meta_json.region_annotations = \"none\"`. Use it for classification + captioning."
        if m["region_annotations"] == "none"
        else "Every annotation carries `bbox_1000`, `point_1000`, `element_modality` and a natural-language `instruction`."
    )
    return f"""# {m['title']} — schema card

`{m['slug']}` · revision **{m['revision']}** · schema v{m['schema_version']}

| | |
|---|---|
| Rows | **{m['rows']:,}** |
| Annotations | **{m['annotations']:,}** |
| Size | {m['bytes'] / 1e6:.1f} MB |
| Task | `{m['task_type']}` |
| Coordinate system | {m['coordinate_system']} |
| License | {m['license_summary']} |
| SHA-256 | `{m['sha256']}` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
{split_lines}

## Columns

| column | type | meaning |
|---|---|---|
{col_lines}

## Region annotations

{photo_note}

## Verify before you train

```bash
sha256sum {m['r2_key']}      # compare with {m['slug']}.checksums.json
python {m['slug']}.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
"""


def render_loader(m: dict) -> str:
    return f'''#!/usr/bin/env python3
"""{m['title']} ({m['slug']}) — revision {m['revision']}.

Reads the 100-row public sample, verifies it parses, and shows what the annotations look like.
    pip install pandas pyarrow pillow
    python {m['slug']}.load_sample.py
"""

import io
import json

import pandas as pd
from PIL import Image

HF_URL = (
    "https://huggingface.co/datasets/DattoResearch/{m['hf_repo_id']}/resolve/main/"
    "sample-train.parquet"
)

df = pd.read_parquet(HF_URL)
print(f"{{len(df)}} sample rows · splits: {{df['split'].value_counts().to_dict()}}")
print(f"columns: {{', '.join(df.columns)}}")

row = df.iloc[0]
print(f"\\nsample_id : {{row['sample_id']}}")
print(f"caption   : {{row.get('caption', '')[:100]}}")
print(f"image     : {{Image.open(io.BytesIO(row['image_webp'])).size}}")

anns = json.loads(row.get("annotations_json") or "[]")
print(f"annotations: {{len(anns)}}")
for a in anns[:3]:
    print(f"  - {{a.get('label')!r}} bbox={{a.get('bbox_1000')}} point={{a.get('point_1000')}}")

# Full pack (after purchase): pass a local path or a signed URL instead of HF_URL.
# df = pd.read_parquet("/path/to/{m['slug']}.parquet")
'''


def build_preview_rows(meta: dict, manifest: dict, limit: int = 20) -> dict:
    from huggingface_hub import hf_hub_download

    path = hf_hub_download(
        repo_id=f"DattoResearch/{meta['hf_repo']}",
        filename="sample-train.parquet",
        repo_type="dataset",
        token=os.environ.get("HF_TOKEN"),
    )
    import pandas as pd

    df = pd.read_parquet(path).head(limit)
    rows: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        thumb = None
        raw = row.get("image_webp")
        if isinstance(raw, (bytes, bytearray)):
            try:
                img = Image.open(io.BytesIO(raw))
                img.thumbnail((180, 180))
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="WEBP", quality=60, method=4)
                thumb = base64.b64encode(buf.getvalue()).decode()
            except Exception:
                thumb = None
        try:
            anns = json.loads(row.get("annotations_json") or "[]")
        except Exception:
            anns = []
        rows.append(
            {
                "sample_id": str(row.get("sample_id")),
                "split": str(row.get("split") or ""),
                "caption": str(row.get("caption") or "")[:180],
                "source_url": str(row.get("source_url") or "")[:200],
                "license": str(row.get("license") or ""),
                "image": {"w": int(row.get("width") or 0), "h": int(row.get("height") or 0), "thumb_webp_b64": thumb},
                "annotations": [
                    {
                        "label": a.get("label"),
                        "category": a.get("category"),
                        "bbox_1000": a.get("bbox_1000"),
                        "point_1000": a.get("point_1000"),
                        "element_modality": a.get("element_modality"),
                        "instruction": (a.get("instruction") or "")[:120],
                    }
                    for a in anns[:8]
                ],
                "annotation_count": len(anns),
            }
        )
    return {
        "slug": meta["slug"],
        "revision": manifest["revision"],
        "generated_at": manifest["generated_at"],
        "coordinate_system": manifest["coordinate_system"],
        "region_annotations": manifest["region_annotations"],
        "rows_shown": len(rows),
        "note": "Real rows from the public 100-row sample — nothing mocked, no login required.",
        "rows": rows,
    }


# --------------------------------------------------------------------------- changelog
def write_changelog(revision: str, entries: list[dict]) -> None:
    """Merge this week's section into web-repo/CHANGELOG.md (newest first, idempotent)."""
    path = WEB / "CHANGELOG.md"
    header = (
        "# Datto Data Warehouse — Changelog\n\n"
        "Every pack carries a `revision` (`YYYY-Www`) that matches `<slug>.manifest.json` in the\n"
        "`datto-datasets` R2 bucket. A defect fix re-issues the pack with a **new SHA-256** and a new\n"
        "revision line here — that is what _Full Remediation_ means in practice.\n"
    )
    today = dt.date.today().isoformat()
    rows = sorted(entries, key=lambda e: e["slug"])
    table = "\n".join(
        f"| `{e['slug']}` | {e['rows']:,} | {e['annotations']:,} | {e['bytes'] / 1e6:.1f} MB | `{e['sha256'][:16]}…` |"
        for e in rows
    )
    section = (
        f"\n## {revision} — companion files + preview rows ({today})\n\n"
        "Added buyer-facing companions to every shipped pack, next to the Parquet in R2:\n"
        "`manifest.json` (rows, splits, SHA-256, revision, schema), `checksums.json`, `README_SCHEMA.md`,\n"
        "`load_sample.py`, and `preview_rows.json` (20 real rows, no login required).\n\n"
        "| pack | rows | annotations | size | sha256 |\n|---|---|---|---|---|\n"
        f"{table}\n\n"
        "Verify any pack: `sha256sum <slug>.parquet` must equal `checksums.json → files[0].sha256`.\n"
    )

    existing = path.read_text(encoding="utf-8") if path.exists() else header
    # drop a previous section for the same revision so re-runs are idempotent
    parts = existing.split("\n## ")
    kept = [p for p in parts[1:] if not p.startswith(f"{revision} ")]
    body = "\n## ".join(kept)
    new_text = header + section + ("\n## " + body if body.strip() else "")
    path.write_text(new_text.rstrip() + "\n", encoding="utf-8")
    print(f"[changelog] wrote {path} ({len(section)} chars for {revision})")


# --------------------------------------------------------------------------- main
def upload(s3, key: str, payload: bytes | str, content_type: str) -> int:
    body = payload.encode() if isinstance(payload, str) else payload
    s3.put_object(Bucket=BUCKET, Key=key, Body=body, ContentType=content_type, CacheControl="public, max-age=300")
    return len(body)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="slug prefix filter")
    ap.add_argument("--skip-hash", action="store_true", help="reuse cached sha256 (no R2 streaming)")
    ap.add_argument("--skip-previews", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revision", default="", help="override revision (default: current ISO week)")
    args = ap.parse_args()

    revision = args.revision or iso_revision()
    s3 = s3_client()
    cache = load_cache()
    built, skipped, failed = [], [], []
    entries: list[dict] = []

    products = sorted(p for p in PRODUCTS.iterdir() if p.is_dir())
    for folder in products:
        meta = product_meta(folder)
        if not meta:
            continue
        if args.only and args.only not in folder.name and args.only not in meta["slug"]:
            continue

        print(f"\n[{meta['slug']}]")
        try:
            head_obj = head(s3, f"{meta['slug']}.parquet")
            size = int(head_obj["ContentLength"])
            etag = str(head_obj.get("ETag", "")).strip('"')
            cached = cache.get(meta["slug"]) or {}
            if cached.get("etag") == etag and cached.get("size") == size and cached.get("sha256"):
                sha = cached["sha256"]
                print(f"  sha256 cached ({size / 1e6:.1f} MB)")
            elif args.skip_hash:
                sha = cached.get("sha256") or "unavailable"
                print(f"  sha256 unavailable (skipped) — size {size / 1e6:.1f} MB")
            else:
                print(f"  hashing {size / 1e6:.1f} MB from R2 …", flush=True)
                sha = stream_sha256(s3, f"{meta['slug']}.parquet", size, meta["slug"])
                cache[meta["slug"]] = {"etag": etag, "size": size, "sha256": sha}
                save_cache(cache)

            manifest = build_manifest(meta, sha, revision, size)
            checksums = build_checksums(manifest)
            card = render_schema_card(manifest)
            loader = render_loader(manifest)

            static_dir = WEB / "data" / "companions"
            static_dir.mkdir(parents=True, exist_ok=True)
            (static_dir / f"{meta['slug']}.manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            (static_dir / f"{meta['slug']}.checksums.json").write_text(json.dumps(checksums, indent=2), encoding="utf-8")
            (static_dir / f"{meta['slug']}.README_SCHEMA.md").write_text(card, encoding="utf-8")
            (static_dir / f"{meta['slug']}.load_sample.py").write_text(loader, encoding="utf-8")

            if args.dry_run:
                print(f"  would upload manifest/checksums/card/loader ({len(card)} chars card)")
            else:
                upload(s3, f"{meta['slug']}.manifest.json", json.dumps(manifest, indent=2), "application/json")
                upload(s3, f"{meta['slug']}.checksums.json", json.dumps(checksums, indent=2), "application/json")
                upload(s3, f"{meta['slug']}.README_SCHEMA.md", card, "text/markdown; charset=utf-8")
                upload(s3, f"{meta['slug']}.load_sample.py", loader, "text/x-python; charset=utf-8")
                print(f"  uploaded manifest + checksums + schema card + loader")

            if not args.skip_previews:
                try:
                    preview = build_preview_rows(meta, manifest)
                    local_dir = WEB / "data" / "preview_rows"
                    local_dir.mkdir(parents=True, exist_ok=True)
                    blob = json.dumps(preview, separators=(",", ":"))
                    (local_dir / f"{meta['slug']}.json").write_text(blob, encoding="utf-8")
                    if not args.dry_run:
                        upload(s3, f"{meta['slug']}.preview_rows.json", blob, "application/json")
                    print(f"  preview rows: {preview['rows_shown']} rows, {len(blob) / 1024:.0f} KB")
                except Exception as exc:
                    skipped.append(f"{meta['slug']} preview: {type(exc).__name__} {exc}"[:120])
                    print(f"  preview skipped: {type(exc).__name__}")

            entries.append(
                {
                    "slug": meta["slug"],
                    "title": meta["title"],
                    "revision": revision,
                    "rows": meta["rows"],
                    "annotations": meta["annotations"],
                    "price_usd": meta["price_usd"],
                    "bytes": size,
                    "sha256": sha,
                    "task_type": manifest["task_type"],
                    "splits": manifest["splits"],
                }
            )
            built.append(meta["slug"])
        except Exception as exc:
            failed.append(f"{meta['slug']}: {type(exc).__name__} {exc}"[:160])
            print(f"  FAILED: {type(exc).__name__} {exc}"[:200])

    if entries and not args.dry_run:
        index_path = FACTORY / "companions_index.json"
        previous = {}
        if index_path.exists():
            try:
                previous = {e["slug"]: e for e in json.loads(index_path.read_text())}
            except Exception:
                previous = {}
        for e in entries:
            previous[e["slug"]] = e
        index_sorted = sorted(previous.values(), key=lambda x: x["slug"])
        index_path.write_text(json.dumps(index_sorted, indent=1))
        public_index = WEB / "data" / "companions_index.json"
        public_index.write_text(json.dumps(index_sorted, indent=1), encoding="utf-8")
        print(f"[companions] public index -> {public_index} ({len(index_sorted)} packs)")
        write_changelog(revision, entries)
        print(f"[companions] index + CHANGELOG updated for {revision} ({len(entries)} packs)")

    print(f"\n[companions] built={len(built)} skipped={len(skipped)} failed={len(failed)} revision={revision}")
    for s in skipped:
        print("  - skip:", s)
    for f in failed:
        print("  - fail:", f)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
