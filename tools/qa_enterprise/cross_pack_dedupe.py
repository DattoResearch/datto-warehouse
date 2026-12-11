#!/usr/bin/env python3
"""Cross-pack duplicate / split-leakage audit using preview rows + manifests.

No production Parquet is downloaded. The audit reads the 20 real preview rows
per pack (public sample), manifest SHA-256 and companions index metadata.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


def _load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def audit(root: Path) -> dict:
    index_path = root / "data" / "companions_index.json"
    index = _load_json(index_path, [])
    if not isinstance(index, list):
        index = []
    packs = []
    shas: dict[str, list[str]] = defaultdict(list)
    samples: dict[str, list[dict]] = defaultdict(list)
    urls: dict[str, list[dict]] = defaultdict(list)
    thumbs: dict[str, list[dict]] = defaultdict(list)
    rows_scanned = 0
    for entry in index:
        if not isinstance(entry, dict):
            continue
        slug = str(entry.get("slug") or "")
        if not slug:
            continue
        pack = {"slug": slug, "rows": entry.get("rows"), "splits": entry.get("splits") or {}}
        packs.append(pack)
        sha = str(entry.get("sha256") or "")
        if sha:
            shas[sha].append(slug)
        preview_path = root / "data" / "preview_rows" / f"{slug}.json"
        preview = _load_json(preview_path, {})
        if not isinstance(preview, dict):
            continue
        pack["preview_rows"] = len(preview.get("rows") or [])
        for row in preview.get("rows") or []:
            if not isinstance(row, dict):
                continue
            rows_scanned += 1
            sid = str(row.get("sample_id") or "")
            split = str(row.get("split") or "")
            url = str(row.get("source_url") or "")
            thumb = ((row.get("image") or {}).get("thumb_webp_b64") or "") if isinstance(row.get("image"), dict) else ""
            if sid:
                samples[sid].append({"slug": slug, "split": split})
            if url:
                urls[url].append({"slug": slug, "split": split, "sample_id": sid})
            if thumb:
                digest = hashlib.sha256(thumb.encode()).hexdigest()
                thumbs[digest].append({"slug": slug, "split": split, "sample_id": sid})

    duplicate_packs = [{"sha256": sha, "packs": slugs} for sha, slugs in shas.items() if len(set(slugs)) > 1]
    duplicate_samples = [{"sample_id": sid, "packs": rows} for sid, rows in samples.items() if len({r["slug"] for r in rows}) > 1]
    duplicate_images = [{"thumb_sha256": digest, "packs": rows} for digest, rows in thumbs.items() if len({r["slug"] for r in rows}) > 1]
    source_overlaps = []
    cross_split_sources = []
    for url, rows in urls.items():
        slugs = {r["slug"] for r in rows}
        if len(slugs) < 2:
            continue
        splits = {r["split"] for r in rows}
        item = {"source_url": url[:240], "packs": rows[:20], "splits": sorted(splits)}
        source_overlaps.append(item)
        if {"train"} & splits and ({"val", "test"} & splits):
            cross_split_sources.append(item)

    findings = []
    if duplicate_packs:
        findings.append(f"{len(duplicate_packs)} identical pack SHA-256 value(s) across packs")
    if duplicate_samples:
        findings.append(f"{len(duplicate_samples)} sample_id value(s) appear in more than one pack")
    if duplicate_images:
        findings.append(f"{len(duplicate_images)} identical preview image(s) appear in more than one pack")
    if cross_split_sources:
        findings.append(f"{len(cross_split_sources)} source URL(s) appear in train and val/test across packs")
    if duplicate_packs or duplicate_images or cross_split_sources:
        status = "FAIL"
    elif duplicate_samples or source_overlaps:
        status = "WARN"
    else:
        status = "PASS"
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": status,
        "packs_audited": len(packs),
        "preview_rows_scanned": rows_scanned,
        "coverage_note": "20 real preview rows per pack; exact row-level hashes remain in each manifest/LICENSE_AUDIT.csv",
        "overlaps": {
            "identical_packs": duplicate_packs,
            "duplicate_sample_ids": duplicate_samples,
            "duplicate_preview_images": duplicate_images,
            "shared_source_urls": source_overlaps,
            "cross_split_source_urls": cross_split_sources,
        },
        "counts": {
            "identical_packs": len(duplicate_packs),
            "duplicate_sample_ids": len(duplicate_samples),
            "duplicate_preview_images": len(duplicate_images),
            "shared_source_urls": len(source_overlaps),
            "cross_split_source_urls": len(cross_split_sources),
        },
        "findings": findings,
        "packs": packs,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit cross-pack duplicate previews and split leakage.")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--out", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    result = audit(root)
    out = Path(args.out) if args.out else root / "data" / "CROSS_PACK_AUDIT.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['status']} packs={result['packs_audited']} preview_rows={result['preview_rows_scanned']} overlaps={result['counts']}")
    return 0 if result["status"] in ("PASS", "WARN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
