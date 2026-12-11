#!/usr/bin/env python3
"""Update data/datasets.json + functions/_lib/catalog.js for the Phase 2 packs.

Run only after all five packs are verified in R2 and their companions exist.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parent
FACTORY = REPO.parents[1] / "datto-factory"
sys.path.insert(0, str(TOOLS / "generators"))
from publish import upsert_catalog  # noqa: E402

SLUGS = [
    "020-modal-obstruction-recovery",
    "021-form-validation-error-states",
    "022-cli-error-fix-traces",
    "023-gui-element-attributes",
    "024-table-to-json-exact",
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
            "profile": config.get("profile", "core"),
            "task_type": config.get("task_type", "gui_grounding"),
            "pillar": config.get("pillar", "Digital AI"),
            "license": config.get("license", "Datto-Original-Capture"),
            "description": config["title"] + " — Datto original capture with verified QA.",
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
    print(f"[catalog] {len(SLUGS)} packs upserted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
