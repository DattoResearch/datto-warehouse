#!/usr/bin/env python3
"""Build (and optionally publish) one Phase 2 mini-pack.

    python tools/generators/build_pack.py --pack 020 --dry-run
    python tools/generators/build_pack.py --pack 020 --publish
    python tools/generators/build_pack.py --batch 2a --publish
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from publish import publish_pack, upsert_catalog  # noqa: E402

PACKS = {
    "020": {
        "module": "gui_modals",
        "slug": "020-modal-obstruction-recovery",
        "title": "Modal Obstruction & Recovery (Cookie / Dialog / Popup)",
        "price_usd": 39,
        "profile": "digital_gui_v2",
        "task_type": "gui_grounding",
        "region_annotations": "bbox_1000 + point_1000",
        "pillar": "Digital AI",
        "min_rows": 800,
        "target": 1200,
    },
    "021": {
        "module": "forms",
        "slug": "021-form-validation-error-states",
        "title": "Form Validation Error States (Inline Errors & Disabled Submit)",
        "price_usd": 49,
        "profile": "digital_gui_v2",
        "task_type": "gui_grounding",
        "region_annotations": "bbox_1000 + point_1000",
        "pillar": "Digital AI",
        "min_rows": 1000,
        "target": 1050,
    },
    "022": {
        "module": "cli_traces",
        "slug": "022-cli-error-fix-traces",
        "title": "CLI Error → Fix Traces (Verified Exit Codes)",
        "price_usd": 49,
        "profile": "digital_cli_trace_v1",
        "task_type": "cli_trace_fix",
        "region_annotations": "none",
        "pillar": "Digital AI",
        "min_rows": 1400,
        "target": 1500,
    },
    "023": {
        "module": "gui_attributes",
        "slug": "023-gui-element-attributes",
        "title": "GUI Element Attributes (Role, ARIA, Text & Coordinates)",
        "price_usd": 59,
        "profile": "digital_gui_v2",
        "task_type": "gui_grounding",
        "region_annotations": "bbox_1000 + point_1000",
        "pillar": "Digital AI",
        "min_rows": 1200,
        "target": 1200,
    },
    "024": {
        "module": "tables",
        "slug": "024-table-to-json-exact",
        "title": "Table to JSON Exact (Cells, Text & Coordinates)",
        "price_usd": 59,
        "profile": "document_table_v1",
        "task_type": "table_to_json",
        "region_annotations": "table_cells_json",
        "pillar": "Digital AI",
        "min_rows": 1000,
        "target": 1000,
    },
}
BATCHES = {"2a": ["020", "021", "022"], "2b": ["023", "024"]}


def build_one(key: str, publish: bool, limit: int = 0, allow_overwrite: bool = False) -> dict:
    spec = PACKS[key]
    module = importlib.import_module(spec["module"])
    records = module.generate(limit)
    meta = {
        "slug": spec["slug"],
        "title": spec["title"],
        "price_usd": spec["price_usd"],
        "profile": spec["profile"],
        "task_type": spec["task_type"],
        "region_annotations": spec["region_annotations"],
        "coordinate_system": "0-1000 normalized, origin top-left" if spec["profile"] != "digital_cli_trace_v1" else "n/a (text trace)",
        "pillar": spec["pillar"],
        "license": "Datto-Original-Capture",
        "description": f"{spec['title']} — Datto original capture with verified QA.",
        "benefits": [
            "Datto-original, commercially safe capture",
            "Group-safe train/val/test split",
            "Five-gate QA report + SHA-256 checksum",
        ],
    }
    if not publish:
        from factory_v2.stream_packer import pack

        result = pack(
            records,
            slug=meta["slug"],
            title=meta["title"],
            profile=meta["profile"],
            out_dir=f"/tmp/datto_dry_{meta['slug']}",
            upload=False,
            min_rows=spec["min_rows"],
            task_type=meta["task_type"],
            license_summary=meta["license"],
        )
        return {
            "slug": meta["slug"],
            "rows": result["rows"],
            "annotations": result["annotations"],
            "splits": result.get("splits", {}),
            "bytes": result["bytes"],
            "sha256": result["sha256"],
            "qa_pass": result["qa"]["pass"],
            "qa_findings": [f for g in result["qa"]["gates"] for f in g["findings"]],
        }
    return publish_pack(meta, records, min_rows=spec["min_rows"], allow_overwrite=allow_overwrite)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", choices=sorted(PACKS), default="")
    ap.add_argument("--batch", choices=sorted(BATCHES), default="")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-overwrite", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    keys = [args.pack] if args.pack else (BATCHES.get(args.batch) or [])
    if not keys:
        ap.error("pass --pack or --batch")

    publish = args.publish and not args.dry_run
    summary = []
    for key in keys:
        print(f"\n=== {key} {PACKS[key]['slug']} ===", flush=True)
        result = build_one(key, publish, args.limit, args.allow_overwrite)
        summary.append(result)
        if args.json:
            print(json.dumps(result, indent=2, default=str))
        else:
            print({k: result.get(k) for k in ("slug", "rows", "annotations", "bytes", "sha256", "qa_pass", "uploaded", "error") if k in result})
    if publish:
        # Catalog is updated only after the whole batch succeeded and every pack
        # is present in R2. The caller may also run it explicitly after 2A+2B.
        pass
    return 0 if all(r.get("qa_pass", True) and not r.get("error") for r in summary) else 1


if __name__ == "__main__":
    sys.exit(main())
