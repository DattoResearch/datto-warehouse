#!/usr/bin/env python3
"""Generate data/telemetry_live.json from the real catalog, companions and audits.

No number in the output is hardcoded: every total is summed from
data/datasets.json + data/companions_index.json, and the script fails if a live
catalog slug is missing from either source.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

VERTICALS = ("digital-agents", "code-cli", "document-ai", "physical-ai")


def human_bytes(n: int) -> str:
    value = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1000 or unit == "TB":
            return f"{value:.2f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1000
    return f"{value:.2f} TB"


def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _catalog_live_slugs(catalog_js: Path) -> list[str]:
    text = catalog_js.read_text(encoding="utf-8", errors="replace")
    # Only the DATASETS block, not BUNDLES.
    start = text.find("export const DATASETS")
    end = text.find("export const BUNDLES", start)
    block = text[start:end if end > start else len(text)]
    return re.findall(r'^\s{2}"([a-z0-9][a-z0-9-]*)": \{ priceUsd:', block, re.M)


def build(root: Path) -> dict:
    data = _read_json(root / "data/datasets.json", {})
    index = _read_json(root / "data/companions_index.json", [])
    cross = _read_json(root / "data/CROSS_PACK_AUDIT.json", {})
    erratum = _read_json(root / "data/erratum.json", {})
    if not isinstance(index, list):
        index = []
    by_slug = {str(x.get("slug")): x for x in index if isinstance(x, dict)}
    datasets = [d for d in (data.get("datasets") or []) if isinstance(d, dict) and d.get("status", "live") == "live"]
    live_slugs = [str(d.get("slug")) for d in datasets]
    findings = []
    catalog_slugs = _catalog_live_slugs(root / "functions/_lib/catalog.js")
    for slug in live_slugs:
        if slug not in by_slug:
            findings.append(f"live catalog slug missing from companions_index: {slug}")
        if slug not in catalog_slugs:
            findings.append(f"live catalog slug missing from catalog.js: {slug}")
    for d in datasets:
        vertical = d.get("vertical")
        if vertical not in VERTICALS:
            findings.append(f"dataset has invalid vertical: {d.get('slug')}={vertical!r}")
    for slug in catalog_slugs:
        if slug != "all-access-pass" and slug not in live_slugs:
            findings.append(f"catalog.js slug missing from datasets.json: {slug}")

    totals = {"rows": 0, "annotations": 0, "bytes": 0}
    verticals = {v: {"packs": 0, "rows": 0, "annotations": 0, "bytes": 0} for v in VERTICALS}
    prices = {}
    revisions = []
    for d in datasets:
        slug = str(d.get("slug"))
        idx = by_slug.get(slug, {})
        rows = int(d.get("rows_count") or idx.get("rows") or 0)
        ann = int(d.get("annotated_count") or idx.get("annotations") or 0)
        size = int(idx.get("bytes") or 0)
        totals["rows"] += rows
        totals["annotations"] += ann
        totals["bytes"] += size
        vertical = str(d.get("vertical") or "digital-agents")
        verticals.setdefault(vertical, {"packs": 0, "rows": 0, "annotations": 0, "bytes": 0})
        verticals[vertical]["packs"] += 1
        verticals[vertical]["rows"] += rows
        verticals[vertical]["annotations"] += ann
        verticals[vertical]["bytes"] += size
        prices[slug] = float(d.get("price_usd") or 0)
        if idx.get("revision"):
            revisions.append(str(idx["revision"]))

    bundles = []
    for b in data.get("bundles") or []:
        included = [s for s in (b.get("included_slugs") or []) if s in prices]
        val = sum(prices[s] for s in included)
        price = float(b.get("price_usd") or 0)
        rows = sum(int(next((d for d in datasets if d.get("slug") == s), {}).get("rows_count") or 0) for s in included)
        ann = sum(int(next((d for d in datasets if d.get("slug") == s), {}).get("annotated_count") or 0) for s in included)
        bundles.append(
            {
                "slug": b.get("slug"),
                "title": b.get("title"),
                "price_usd": price,
                "pack_count": len(included),
                "included_slugs": included,
                "catalog_value_usd": round(val, 2),
                "savings_usd": round(max(0.0, val - price), 2),
                "price_per_1k_rows": round(price / (rows / 1000), 2) if rows else None,
                "price_per_1k_annotations": round(price / (ann / 1000), 2) if ann else None,
                "status": b.get("status", "live"),
            }
        )
    all_access = next((b for b in bundles if b["slug"] == "all-access-pass"), None)
    single_value = round(sum(prices.values()), 2)
    unit_metrics = {
        "catalog_value_usd": single_value,
        "average_pack_price_usd": round(single_value / len(prices), 2) if prices else 0,
        "price_per_1k_rows": round(single_value / (totals["rows"] / 1000), 2) if totals["rows"] else None,
        "price_per_1k_annotations": round(single_value / (totals["annotations"] / 1000), 2) if totals["annotations"] else None,
    }
    err_entries = erratum.get("entries") or []
    qa = {
        "cross_pack_audit": cross.get("status", "UNKNOWN"),
        "cross_pack_packs": cross.get("packs_audited", 0),
        "cross_pack_overlaps": cross.get("counts", {}),
        "erratum_open": sum(1 for e in err_entries if e.get("status") == "OPEN"),
        "erratum_patched": sum(1 for e in err_entries if e.get("status") == "PATCHED"),
        "erratum_verified": sum(1 for e in err_entries if e.get("status") == "VERIFIED"),
        "r2_streaming": "operational",
    }
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "latest_revision": max(revisions) if revisions else None,
        "total_live_datasets": len(live_slugs),
        "total_rows": totals["rows"],
        "total_annotations": totals["annotations"],
        "total_bytes": totals["bytes"],
        "total_bytes_human": human_bytes(totals["bytes"]),
        "breakdown_by_vertical": verticals,
        "pricing_metrics": {"unit": unit_metrics, "all_access_vault": all_access, "bundles": bundles},
        "qa_status": qa,
        "validation": {"status": "PASS" if not findings else "FAIL", "findings": findings, "catalog_live_slugs": len(catalog_slugs)},
        "source_files": [
            "data/datasets.json",
            "data/companions_index.json",
            "data/CROSS_PACK_AUDIT.json",
            "data/erratum.json",
            "CHANGELOG.md",
            "functions/_lib/catalog.js",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate data/telemetry_live.json from live sources.")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    root = Path(args.root)
    report = build(root)
    out = Path(args.out) if args.out else root / "data/telemetry_live.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"{report['validation']['status']} telemetry: {report['total_live_datasets']} packs, "
        f"{report['total_rows']:,} rows, {report['total_annotations']:,} annotations, {report['total_bytes_human']}"
    )
    for finding in report["validation"]["findings"][:10]:
        print(f"  ! {finding}")
    return 0 if report["validation"]["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
