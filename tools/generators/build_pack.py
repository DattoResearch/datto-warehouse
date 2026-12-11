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
    "025": {
        "module": "physical.gauge",
        "slug": "025-industrial-panel-gauge-reading",
        "title": "Industrial Panel & Gauge Reading",
        "price_usd": 69,
        "profile": "physical_vision_v1",
        "task_type": "instrument_reading",
        "region_annotations": "bbox_1000 + point_1000 + sensor reading",
        "pillar": "Physical AI",
        "sub_pillar": "PHYSICAL AI",
        "license": "Apache-2.0",
        "min_rows": 1000,
        "target": 1464,
        "source_url": "https://huggingface.co/datasets/goodcoffee/Meter_Reading",
        "source_note": "goodcoffee/Meter_Reading (Apache-2.0), synthetic simulator renders with measured values",
        "description": "Industrial panel and gauge frames with gauge/needle/casing boxes, numeric readings, ranges, tolerance, and explicit glare/off hard negatives.",
        "benefits": [
            "Numeric gauge readings from simulator ground truth, not OCR guesses",
            "Glare and off-state hard negatives with explicit reading_status",
            "Group-safe train/val/test split and per-row Apache-2.0 provenance",
        ],
        "annotations_note": "Gauge face, casing and needle boxes plus numeric sensor readings; edge variants marked in meta.",
        "domains": "Industrial Vision / IoT",
        "thumbnail_type": "physical-scene",
    },
    "026": {
        "module": "physical.pcb",
        "slug": "026-pcb-hardware-defect-grounding",
        "title": "PCB Hardware Defect Grounding",
        "price_usd": 69,
        "profile": "physical_vision_v1",
        "task_type": "pcb_defect_grounding",
        "region_annotations": "bbox_1000 + defect class",
        "pillar": "Physical AI",
        "sub_pillar": "PHYSICAL AI",
        "license": "CC-BY-4.0 + Datto-Original-Capture",
        "min_rows": 1200,
        "target": 1200,
        "source_url": "https://huggingface.co/datasets/rltjr/pcb-defect-v2",
        "source_note": "rltjr/pcb-defect-v2 (CC-BY-4.0) defect tiles + Datto-Original-Capture clean boards",
        "description": "PCB inspection rows across eight defect classes with tight boxes, plus clean-board hard negatives to measure false positives.",
        "benefits": [
            "Eight YOLO defect classes with real boxes, not model guesses",
            "15% clean-board hard negatives, clearly marked is_negative",
            "Perceptual clustering prevents near-duplicate tile leakage",
        ],
        "annotations_note": "YOLO defect boxes and class names; clean boards are deterministic Datto renders.",
        "domains": "Industrial Inspection",
        "thumbnail_type": "physical-scene",
    },
    "027": {
        "module": "physical.egocentric",
        "slug": "027-egocentric-affordance-keyframes",
        "title": "Egocentric Affordance Keyframes",
        "price_usd": 79,
        "profile": "physical_vision_v1",
        "task_type": "egocentric_affordance",
        "region_annotations": "bbox_1000 + point_1000",
        "pillar": "Physical AI",
        "sub_pillar": "PHYSICAL AI",
        "license": "Apache-2.0",
        "min_rows": 1000,
        "target": 1200,
        "source_url": "https://huggingface.co/datasets/builddotai/Egocentric-10K-Evaluation",
        "source_note": "Build AI Egocentric-10K Evaluation (Apache-2.0), real head-mounted factory footage",
        "description": "Real egocentric factory keyframes with hand boxes and index-fingertip interaction points for VLA and manipulation models.",
        "benefits": [
            "Real head-mounted factory footage, not staged studio scenes",
            "Hand boxes and interaction points for grasp/approach targets",
            "MediaPipe pre-labels declared per row; no human-ground-truth claim",
        ],
        "annotations_note": "MediaPipe hand boxes and index-fingertip points; source hand-count labels retained in meta.",
        "domains": "Robotics / VLA",
        "thumbnail_type": "physical-scene",
    },
    "028": {
        "module": "physical.shelf",
        "slug": "028-retail-shelf-logistics-dense",
        "title": "Retail Shelf & Logistics Dense Detection",
        "price_usd": 69,
        "profile": "physical_vision_v1",
        "task_type": "retail_shelf_detection",
        "region_annotations": "dense bbox_1000 + SKU label",
        "pillar": "Physical AI",
        "sub_pillar": "PHYSICAL AI",
        "license": "CC-BY-4.0",
        "min_rows": 1200,
        "target": 1200,
        "source_url": "https://huggingface.co/datasets/shelfwise-by-form/SKUs_on_shelves_PL",
        "source_note": "ShelfWise SKUs_on_shelves_PL (CC-BY-4.0), real Polish store shelves in COCO format",
        "description": "Dense retail shelf detection with product boxes and SKU/category labels for inventory and planogram agents.",
        "benefits": [
            "Real store shelves with dense COCO product boxes",
            "SKU/category labels from the source annotation set",
            "Group-safe split and per-row CC-BY-4.0 provenance",
        ],
        "annotations_note": "COCO product boxes with source category/SKU names; no OCR guesses.",
        "domains": "Retail / Logistics",
        "thumbnail_type": "physical-scene",
    },
}
BATCHES = {"2a": ["020", "021", "022"], "2b": ["023", "024"], "3a": ["025", "026"], "3b": ["027", "028"]}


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
        "sub_pillar": spec.get("sub_pillar", "DIGITAL AI"),
        "license": spec.get("license", "Datto-Original-Capture"),
        "description": spec.get("description", f"{spec['title']} — verified Datto pack."),
        "benefits": spec.get("benefits") or [
            "Commercially licensed source with per-row provenance",
            "Group-safe train/val/test split",
            "Five-gate QA report + SHA-256 checksum",
        ],
        "source_url": spec.get("source_url", "https://datto-warehouse.pages.dev"),
        "source_note": spec.get("source_note", ""),
        "annotations_note": spec.get("annotations_note", "Verified annotations with group-safe splits."),
        "domains": spec.get("domains", "Datto original captures"),
        "thumbnail_type": spec.get("thumbnail_type", "physical-scene"),
        "preview_type": spec.get("preview_type", "physical"),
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
            min_rows=min(spec["min_rows"], limit) if limit else spec["min_rows"],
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
