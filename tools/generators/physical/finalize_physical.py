#!/usr/bin/env python3
"""Update data/datasets.json + functions/_lib/catalog.js for Physical AI 025–028.

Run only after all four packs are live in R2 and their companions exist.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

GENERATORS = Path(__file__).resolve().parents[1]
TOOLS = GENERATORS.parent
REPO = TOOLS.parent
FACTORY = REPO.parents[1] / "datto-factory"
sys.path.insert(0, str(GENERATORS))
from publish import upsert_catalog  # noqa: E402

SLUGS = [
    "025-industrial-panel-gauge-reading",
    "026-pcb-hardware-defect-grounding",
    "027-egocentric-affordance-keyframes",
    "028-retail-shelf-logistics-dense",
]


def main() -> int:
    for slug in SLUGS:
        manifest_path = REPO / "data" / "companions" / f"{slug}.manifest.json"
        config_path = FACTORY / "products" / slug / "config.json"
        if not manifest_path.exists() or not config_path.exists():
            print(f"error: missing manifest/config for {slug}; publish + companions first", file=sys.stderr)
            return 1
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        config = json.loads(config_path.read_text(encoding="utf-8"))
        spec = {
            "slug": slug,
            "title": config["title"],
            "price_usd": config["price_usd"],
            "profile": config.get("profile", "physical_vision_v1"),
            "task_type": config.get("task_type", "physical_vision"),
            "pillar": config.get("pillar", "Physical AI"),
            "sub_pillar": config.get("sub_pillar", "PHYSICAL AI"),
            "license": config.get("license", "CC-BY-4.0"),
            "description": config.get("description") or config["title"],
            "benefits": config.get("benefits") or [],
            "source_url": config.get("source_url") or "",
            "annotations_note": config.get("annotations_note") or "Verified physical annotations with per-row licence provenance.",
            "domains": config.get("domains") or "Physical AI",
            "thumbnail_type": config.get("thumbnail_type") or "physical-scene",
            "preview_type": config.get("preview_type") or "physical",
        }
        result = {
            "rows": manifest["rows"],
            "annotations": manifest["annotations"],
            "bytes": manifest["bytes"],
            "sha256": manifest["sha256"],
            "splits": manifest.get("splits") or {},
        }
        preview = f"assets/previews/{slug}-preview.webp"
        hf_url = (manifest.get("sample") or {}).get("hf_repo") or f"https://huggingface.co/datasets/DattoResearch/{slug}-sample"
        upsert_catalog(spec, result, preview, hf_url)
        print(f"[catalog] {slug} -> {manifest['rows']:,} rows, sha {manifest['sha256'][:16]}")
    print(f"[catalog] {len(SLUGS)} physical packs upserted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
