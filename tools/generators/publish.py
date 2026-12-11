#!/usr/bin/env python3
"""Publish one Phase 2 pack: QA -> HF sample -> R2 -> product metadata -> companions.

All secrets come from `datto-factory/.env` (R2 + HF) and are never printed. The
bucket defaults to `datto-datasets`; the new Important.env R2 keys cannot see it,
so this publisher deliberately uses the factory's proven credentials.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parent
FACTORY = REPO.parents[1] / "datto-factory"
BUCKET = "datto-datasets"

sys.path.insert(0, str(TOOLS))
from factory_v2.schema_contract import columns_for_profile  # noqa: E402
from factory_v2.stream_packer import R2Uploader, hash_file, pack  # noqa: E402


def load_factory_env() -> dict:
    keys = ("R2_ENDPOINT", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "HF_TOKEN", "GITHUB_TOKEN", "R2_BUCKET_NAME")
    env = {key: os.environ.get(key, "") for key in keys}
    path = FACTORY / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    for key in keys:
        if env.get(key):
            os.environ.setdefault(key, env[key])
    return env


def s3_uploader() -> R2Uploader:
    env = load_factory_env()
    missing = [k for k in ("R2_ENDPOINT", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY") if not (env.get(k) or os.environ.get(k))]
    if missing:
        raise RuntimeError("missing R2 credentials: " + ", ".join(missing))
    bucket = env.get("R2_BUCKET_NAME") or os.environ.get("R2_BUCKET_NAME") or BUCKET
    return R2Uploader(
        bucket=bucket,
        endpoint=env.get("R2_ENDPOINT") or os.environ["R2_ENDPOINT"],
        access_key=env.get("R2_ACCESS_KEY_ID") or os.environ["R2_ACCESS_KEY_ID"],
        secret_key=env.get("R2_SECRET_ACCESS_KEY") or os.environ["R2_SECRET_ACCESS_KEY"],
    )


def sample_parquet(parquet: Path, target: Path, rows: int = 100) -> int:
    import pyarrow as pa
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(parquet)
    batches = []
    taken = 0
    for batch in pf.iter_batches(batch_size=min(rows, 100)):
        batches.append(batch)
        taken += batch.num_rows
        if taken >= rows:
            break
    table = pa.Table.from_batches(batches).slice(0, rows)
    pq.write_table(table, target, compression="snappy")
    return table.num_rows


def hf_card(spec: dict, rows: int, splits: dict) -> str:
    cols = columns_for_profile(spec.get("profile", "core"))
    lic = str(spec.get("license", "Datto-Original-Capture"))
    if lic.upper().startswith("APACHE"):
        license_block = ["license: apache-2.0"]
    elif "CC-BY-4.0" in lic.upper() and "+" not in lic:
        license_block = ["license: cc-by-4.0"]
    elif lic.upper() == "MIT":
        license_block = ["license: mit"]
    else:
        safe_name = "".join(ch if (ch.isalnum() or ch in ".-") else "-" for ch in lic.lower())
        safe_name = "-".join(part for part in safe_name.split("-") if part) or "other"
        license_block = ["license: other", "license_name: " + safe_name]
    lines = [
        "---",
        *license_block,
        "pretty_name: " + spec["title"],
        "task_categories:",
        "  - image-to-text",
        "---",
        "",
        f"# {spec['title']}",
        "",
        f"- slug: `{spec['slug']}`",
        f"- rows: **{rows:,}**",
        f"- splits: {', '.join(f'{k}={v:,}' for k, v in sorted(splits.items()))}",
        f"- license: `{lic}`",
        f"- source: {spec.get('source_note') or spec.get('source_url') or 'see pack metadata'}",
        "",
        "## Sample",
        "`sample-train.parquet` contains up to 100 real rows. The full pack is available at",
        "https://datto-warehouse.pages.dev.",
        "",
        "## Schema",
        "| column | type | description |",
        "|---|---|---|",
    ]
    for c in cols:
        lines.append(f"| `{c['name']}` | `{c['type']}` | {c['description']} |")
    lines += [
        "",
        "Coordinates are 0–1000, origin top-left. Every row carries `image_webp`, the",
        "SHA-256 of those bytes, a task instruction and a group-safe split.",
    ]
    return "\n".join(lines)


def publish_hf(parquet: Path, spec: dict, rows: int, splits: dict, work: Path) -> str:
    from huggingface_hub import HfApi

    env = load_factory_env()
    token = env.get("HF_TOKEN") or os.environ.get("HF_TOKEN")
    if not token:
        raise RuntimeError("HF_TOKEN missing")
    api = HfApi(token=token)
    me = api.whoami()
    namespace = me.get("name") or "DattoResearch"
    repo = f"{namespace}/{spec['slug']}-sample"
    sample = work / "sample-train.parquet"
    sample_parquet(parquet, sample, rows=100)
    card = work / "README.md"
    card.write_text(hf_card(spec, rows, splits), encoding="utf-8")
    api.create_repo(repo_id=repo, repo_type="dataset", exist_ok=True, private=False)
    api.upload_file(path_or_fileobj=str(sample), path_in_repo="sample-train.parquet", repo_id=repo, repo_type="dataset")
    api.upload_file(path_or_fileobj=str(card), path_in_repo="README.md", repo_id=repo, repo_type="dataset")
    return f"https://huggingface.co/datasets/{repo}"


def upload_r2(parquet: Path, spec: dict, qa_artifacts: dict, manifest: dict, sha256: str, size: int, allow_overwrite: bool = False) -> str:
    uploader = s3_uploader()
    key = f"{spec['slug']}.parquet"
    existing = uploader.exists(key)
    if existing is not None and not allow_overwrite:
        raise RuntimeError(f"{key} already exists in R2 ({existing} bytes); refusing to overwrite")
    uploaded_sha, uploaded_bytes, _ = uploader.upload(parquet, key)
    if uploaded_sha != sha256 or uploaded_bytes != size:
        raise RuntimeError("R2 upload integrity mismatch")
    if uploader.exists(key) != size:
        raise RuntimeError("R2 ContentLength mismatch")
    for name, path in qa_artifacts.items():
        p = Path(path)
        uploader.put_bytes(
            f"{spec['slug']}.{p.name}",
            p.read_bytes(),
            "application/json" if p.suffix == ".json" else "text/csv",
        )
    uploader.put_bytes(f"{spec['slug']}.manifest.json", json.dumps(manifest, indent=2).encode(), "application/json")
    return key


def _first_images(parquet: Path, limit: int = 20) -> list[dict]:
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(parquet)
    rows = []
    for batch in pf.iter_batches(batch_size=limit):
        data = batch.to_pydict()
        for i in range(batch.num_rows):
            if len(rows) >= limit:
                return rows
            rows.append({k: data[k][i] for k in data})
    return rows


def preview_asset(parquet: Path, spec: dict) -> tuple[str, list[dict]]:
    from PIL import Image

    rows = _first_images(parquet, 20)
    out_dir = REPO / "assets" / "previews"
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_path = out_dir / f"{spec['slug']}-preview.webp"
    first = rows[0]["image_webp"]
    im = Image.open(io.BytesIO(first)).convert("RGB")
    im.thumbnail((720, 720))
    quality = 82
    while True:
        buf = io.BytesIO()
        im.save(buf, format="WEBP", quality=quality, method=4)
        data = buf.getvalue()
        if len(data) <= 80_000 or quality <= 30:
            break
        quality -= 8
    preview_path.write_bytes(data)
    return str(preview_path.relative_to(REPO)), rows


def preview_rows_json(spec: dict, rows: list[dict], revision: str) -> dict:
    from PIL import Image

    out = []
    for row in rows:
        thumb = None
        raw = row.get("image_webp")
        if isinstance(raw, (bytes, bytearray)):
            try:
                im = Image.open(io.BytesIO(raw))
                im.thumbnail((180, 180))
                buf = io.BytesIO()
                im.convert("RGB").save(buf, format="WEBP", quality=60, method=4)
                thumb = base64.b64encode(buf.getvalue()).decode()
            except Exception:
                thumb = None
        try:
            anns = json.loads(row.get("annotations_json") or "[]")
        except Exception:
            anns = []
        out.append(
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
        "slug": spec["slug"],
        "revision": revision,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "coordinate_system": spec.get("coordinate_system", "0-1000 normalized, origin top-left"),
        "region_annotations": spec.get("region_annotations", "bbox_1000 + point_1000"),
        "rows_shown": len(out),
        "rows": out,
    }


def register_product(spec: dict, result: dict, qa_artifacts: dict) -> str:
    slug = spec["slug"]
    product = FACTORY / "products" / slug
    (product / "dist").mkdir(parents=True, exist_ok=True)
    config = {
        "slug": slug,
        "title": spec["title"],
        "pillar": spec.get("pillar", "Digital AI"),
        "sub_pillar": spec.get("sub_pillar", "DIGITAL AI"),
        "price_usd": int(spec["price_usd"]),
        "license": spec.get("license", "Datto-Original-Capture"),
        "hf_repo_suffix": f"{slug}-sample",
        "profile": spec.get("profile", "core"),
        "schema_version": "2.0",
        "columns": columns_for_profile(spec.get("profile", "core")),
        "task_type": spec.get("task_type", "gui_grounding"),
        "coordinate_system": spec.get("coordinate_system", "0-1000 normalized, origin top-left"),
        "region_annotations": spec.get("region_annotations", "bbox_1000 + point_1000"),
        "description": spec.get("description", spec["title"]),
        "benefits": spec.get("benefits") or [],
        "source_url": spec.get("source_url", "https://datto-warehouse.pages.dev"),
        "source_note": spec.get("source_note", ""),
        "annotations_note": spec.get("annotations_note", "Verified annotations with group-safe splits."),
        "domains": spec.get("domains", "Datto original captures"),
        "thumbnail_type": spec.get("thumbnail_type", "physical-scene"),
        "preview_type": spec.get("preview_type", "physical"),
        "target_rows": result["rows"],
    }
    (product / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    state = {
        "stage": "PUBLISHED_R2",
        "history": [
            {"stage": "INIT", "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
            {"stage": "PACKAGED", "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
            {"stage": "PUBLISHED_R2", "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
        ],
        "metrics": {
            "full_rows": result["rows"],
            "annotated_items": result["annotations"],
            "full_bytes": result["bytes"],
            "splits": result.get("splits", {}),
            "quality_pass": bool(result["qa"]["pass"]),
        },
    }
    (product / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    for name, path in qa_artifacts.items():
        shutil.copy2(path, product / "dist" / Path(path).name)
    (product / "dist" / "README.md").write_text(
        f"# {spec['title']}\n\nslug: `{slug}`\nrows: {result['rows']:,}\nannotations: {result['annotations']:,}\n"
        f"license: {config['license']}\nsha256: {result['sha256']}\n",
        encoding="utf-8",
    )
    return str(product)


def run_companions(slug: str) -> tuple[bool, str]:
    env = {**os.environ, "DATTO_FACTORY": str(FACTORY)}
    proc = subprocess.run(
        [sys.executable, str(TOOLS / "build_companions.py"), "--only", slug],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )
    return proc.returncode == 0, (proc.stdout or proc.stderr or "")[-3000:]


def publish_pack(spec: dict, records: list[dict], min_rows: int = 50, allow_overwrite: bool = False) -> dict:
    slug = spec["slug"]
    work = Path(tempfile.mkdtemp(prefix=f"datto_publish_{slug}_"))
    try:
        parquet = work / f"{slug}.parquet"
        result = pack(
            records,
            slug=slug,
            title=spec["title"],
            profile=spec.get("profile", "core"),
            out_dir=work / "qa",
            upload=False,
            keep_parquet=parquet,
            min_rows=min_rows,
            task_type=spec.get("task_type", "gui_grounding"),
            license_summary=spec.get("license", "Datto-Original-Capture"),
        )
        if not result["qa"]["pass"]:
            return {"ok": False, "stage": "qa", "result": result}
        qa_artifacts = result.get("artifacts") or {}
        hf_url = publish_hf(parquet, spec, result["rows"], result.get("splits", {}), work)
        key = upload_r2(parquet, spec, qa_artifacts, result["manifest"], result["sha256"], result["bytes"], allow_overwrite=allow_overwrite)
        product = register_product(spec, result, qa_artifacts)
        preview_rel, preview_rows = preview_asset(parquet, spec)
        (REPO / "data" / "preview_rows").mkdir(parents=True, exist_ok=True)
        (REPO / "data" / "preview_rows" / f"{slug}.json").write_text(
            json.dumps(preview_rows_json(spec, preview_rows, result["manifest"]["revision"]), separators=(",", ":")),
            encoding="utf-8",
        )
        companions_ok, companions_out = run_companions(slug)
        return {
            "ok": True,
            "slug": slug,
            "rows": result["rows"],
            "annotations": result["annotations"],
            "bytes": result["bytes"],
            "sha256": result["sha256"],
            "splits": result.get("splits", {}),
            "hf_url": hf_url,
            "r2_key": key,
            "product": product,
            "preview": preview_rel,
            "companions_ok": companions_ok,
            "companions_output": companions_out,
            "qa": result["qa"],
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)


def upsert_catalog(spec: dict, result: dict, preview_rel: str, hf_url: str) -> None:
    path = REPO / "data" / "datasets.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = {
        "slug": spec["slug"],
        "title": spec["title"],
        "pillar": spec.get("pillar", "Digital AI"),
        "sub_pillar": spec.get("sub_pillar", "DIGITAL AI"),
        "badge": "LIVE • " + spec.get("pillar", "DIGITAL AI").upper(),
        "featured": False,
        "price_usd": int(spec["price_usd"]),
        "rows_count": int(result["rows"]),
        "annotated_count": int(result["annotations"]),
        "thumbnail_type": spec.get("thumbnail_type", "dashboard-ui"),
        "summary": f"{result['rows']:,} rows • {result['annotations']:,} annotations",
        "short_metrics": [
            {"icon": "image", "label": "Rows", "value": f"{result['rows']:,}"},
            {"icon": "crosshair", "label": "Annotations", "value": f"{result['annotations']:,}"},
        ],
        "description": spec.get("description", spec["title"]),
        "formats": [".parquet", ".json", ".webp"],
        "metrics": {
            "rows_label": f"{result['rows']:,}",
            "elements_label": f"{result['annotations']:,}",
            "coords_label": "0–1000",
            "format_label": "Parquet",
            "license_label": spec.get("license", "Datto-Original-Capture"),
            "size_label": f"{result['bytes'] / 1e6:.1f} MB",
        },
        "size_short": f"{result['bytes'] / 1e6:.1f} MB",
        "hf_sample_url": hf_url,
        "preview_image": preview_rel,
        "quality_pass": True,
        "annotations": spec.get("annotations_note", "Datto-original DOM ground truth (no OCR, no invented boxes)"),
        "benefits": spec.get("benefits") or ["Commercially safe original capture", "Group-safe train/val/test", "Verified SHA-256 + QA report"],
        "columns": [
            {"name": c["name"], "type": c["type"], "desc": c["description"]}
            for c in columns_for_profile(spec.get("profile", "core"))
        ],
        "distribution": ", ".join(f"{k} {v:,}" for k, v in sorted(result.get("splits", {}).items())),
        "domains": spec.get("domains", "Datto original captures"),
        "faqs": [],
        "sample_schema": {"sample_id": "string", "source_url": "string", "split": "train|val|test"},
        "preview_screen": {
            "url": spec.get("source_url", "https://datto.local"),
            "tab_title": spec["title"],
            "callout_count": 1,
            "type": spec.get("preview_type", "digital"),
        },
        "preview_boxes": [],
    }
    existing = {d["slug"]: i for i, d in enumerate(data["datasets"])}
    if spec["slug"] in existing:
        data["datasets"][existing[spec["slug"]]] = entry
    else:
        data["datasets"].append(entry)
    data["datasets"] = sorted(data["datasets"], key=lambda d: d["slug"])
    total_rows = sum(int(d.get("rows_count") or 0) for d in data["datasets"])
    total_ann = sum(int(d.get("annotated_count") or 0) for d in data["datasets"])
    stats = data.setdefault("stats", {})
    stats["verified_datasets"] = str(len(data["datasets"]))
    stats["annotated_objects"] = f"{total_ann:,}"
    stats["coordinate_system"] = "0–1000"
    stats["license_summary"] = "Datto-Original-Capture / Apache-2.0 / BSD-3-Clause / CC-BY-4.0 / CC0 / ISC / MIT / Public Domain"
    bundle = data.get("all_access_pass") or {}
    bundle["title"] = f"All-Access Warehouse Pass (All {len(data['datasets'])} Datasets)"
    bundle["summary"] = f"Unlock all {len(data['datasets'])} live dataset packs ({total_ann:,} annotations) with lifetime R2 mirror updates and LICENSE_AUDIT.csv."
    bundle["description"] = f"One license covering every Datto dataset — {len(data['datasets'])} packs, {total_ann:,} annotations, unified index Parquet."
    bundle["size_label"] = f"ML-Ready Parquet Bundle • {total_rows:,} rows across {len(data['datasets'])} packs"
    data["all_access_pass"] = bundle
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    subprocess.run(
        [sys.executable, str(FACTORY / "generate_catalog_module.py")],
        cwd=str(FACTORY),
        check=True,
    )
