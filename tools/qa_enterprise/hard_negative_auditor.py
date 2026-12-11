#!/usr/bin/env python3
"""Audit hard-negative coverage for GUI and Physical packs.

Streams only the `is_negative`, `ui_state`, `meta_json`, `kind`, `split` columns
from R2 with Range requests (or reads a local Parquet in tests). Produces
data/HARD_NEGATIVE_AUDIT.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parquet_source import R2RangeFile  # noqa: E402

APPLICABLE = {"digital_gui_v2", "physical_vision_v1"}


def _is_negative(meta: dict) -> bool:
    if meta.get("is_negative") is True:
        return True
    if meta.get("clean_board") is True:
        return True
    if meta.get("has_active_reading") is False:
        return True
    if str(meta.get("reading_status") or "").lower() in ("glare", "off"):
        return True
    return False


def audit_pack(slug: str, profile: str, pillar: str, local_dir: Path | None = None) -> dict:
    import pyarrow.parquet as pq

    if profile not in APPLICABLE:
        return {"slug": slug, "profile": profile, "applicable": False, "rows": 0, "negative_rows": 0, "ratio": None, "score": None, "status": "N/A"}
    if local_dir:
        source = str(local_dir / f"{slug}.parquet")
    else:
        source = R2RangeFile(f"{slug}.parquet")
    pf = pq.ParquetFile(source)
    names = set(pf.schema_arrow.names)
    cols = [c for c in ("is_negative", "ui_state", "meta_json", "kind", "split") if c in names]
    rows = negative = 0
    bad_meta = 0
    for batch in pf.iter_batches(batch_size=512, columns=cols):
        data = batch.to_pydict()
        n = batch.num_rows
        rows += n
        for i in range(n):
            neg = bool(data.get("is_negative", [False] * n)[i])
            state = str(data.get("ui_state", [""] * n)[i] or "").lower()
            if state in ("error", "disabled", "modal-open"):
                neg = True
            raw = data.get("meta_json", [""] * n)[i]
            if raw and not neg:
                try:
                    neg = _is_negative(json.loads(raw))
                except Exception:
                    bad_meta += 1
            negative += int(neg)
    ratio = negative / rows if rows else 0.0
    if ratio >= 0.15:
        score = 100
    elif ratio >= 0.10:
        score = 80
    elif ratio >= 0.05:
        score = 60
    elif ratio > 0:
        score = 40
    else:
        score = 0
    status = "PASS" if ratio >= 0.10 else "NEEDS_MORE_NEGATIVES"
    return {
        "slug": slug,
        "profile": profile,
        "pillar": pillar,
        "applicable": True,
        "rows": rows,
        "negative_rows": negative,
        "ratio": round(ratio, 4),
        "score": score,
        "status": status,
        "bad_meta_rows": bad_meta,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit hard-negative coverage across GUI/Physical packs.")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--local-dir", default="", help="directory of <slug>.parquet for tests/offline")
    ap.add_argument("--out", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    data = json.loads((root / "data" / "datasets.json").read_text(encoding="utf-8"))
    results = []
    for entry in data.get("datasets") or []:
        slug = str(entry.get("slug") or "")
        if not slug:
            continue
        manifest_path = root / "data" / "companions" / f"{slug}.manifest.json"
        profile = ""
        task_type = ""
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            profile = str(manifest.get("profile") or "")
            task_type = str(manifest.get("task_type") or "")
        if not profile:
            if task_type == "cli_trace_fix":
                profile = "digital_cli_trace_v1"
            elif task_type == "table_to_json":
                profile = "document_table_v1"
            elif "physical" in str(entry.get("pillar") or "").lower():
                profile = "physical_vision_v1"
            else:
                profile = "digital_gui_v2"
        try:
            results.append(audit_pack(slug, profile, str(entry.get("pillar") or ""), Path(args.local_dir) if args.local_dir else None))
        except Exception as exc:
            results.append({"slug": slug, "profile": profile, "applicable": True, "rows": 0, "negative_rows": 0, "ratio": None, "score": 0, "status": "ERROR", "error": type(exc).__name__})
    applicable = [r for r in results if r.get("applicable")]
    failing = [r for r in applicable if r.get("status") == "NEEDS_MORE_NEGATIVES"]
    report = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "PASS" if not failing else "WARN",
        "packs_audited": len(results),
        "applicable_packs": len(applicable),
        "needs_more_negatives": len(failing),
        "results": results,
    }
    out = Path(args.out) if args.out else root / "data" / "HARD_NEGATIVE_AUDIT.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['status']} packs={report['packs_audited']} applicable={report['applicable_packs']} needs_more={report['needs_more_negatives']}")
    return 0 if report["status"] in ("PASS", "WARN") else 1


if __name__ == "__main__":
    raise SystemExit(main())
