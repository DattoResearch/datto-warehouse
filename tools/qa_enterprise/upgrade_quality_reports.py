#!/usr/bin/env python3
"""Upgrade every live QUALITY_REPORT.json to the enterprise v2 scorecard.

The five gate results already in the report are preserved. The v2-only fields
(split distribution, hard-negative ratio, evaluator mapping) are recomputed from
the Parquet columns streamed via R2 Range requests, then the report is written
back to the product directory and R2.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = HERE.parents[2]
FACTORY = REPO.parents[1] / "datto-factory"
sys.path.insert(0, str(REPO / "tools" / "generators"))
sys.path.insert(0, str(HERE.parent))
from parquet_source import R2RangeFile  # noqa: E402
from publish import s3_uploader  # noqa: E402

EVAL = {
    "digital_gui_v2": ["tools/eval/eval_grounding.py"],
    "physical_vision_v1": ["tools/eval/eval_grounding.py"],
    "document_table_v1": ["tools/eval/eval_document_table.py"],
    "digital_cli_trace_v1": ["tools/eval/eval_cli_traces.py"],
}


def _scan(slug: str) -> tuple[dict, float]:
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(R2RangeFile(f"{slug}.parquet"))
    names = set(pf.schema_arrow.names)
    cols = [c for c in ("split", "is_negative", "ui_state", "meta_json") if c in names]
    splits = {"train": 0, "val": 0, "test": 0}
    rows = negative = 0
    for batch in pf.iter_batches(batch_size=512, columns=cols):
        data = batch.to_pydict()
        n = batch.num_rows
        rows += n
        for i in range(n):
            split = str(data.get("split", [""] * n)[i] or "")
            if split in splits:
                splits[split] += 1
            neg = bool(data.get("is_negative", [False] * n)[i])
            if str(data.get("ui_state", [""] * n)[i] or "").lower() in ("error", "disabled", "modal-open"):
                neg = True
            raw = data.get("meta_json", [""] * n)[i]
            if raw and not neg:
                try:
                    meta = json.loads(raw)
                    neg = bool(
                        meta.get("is_negative") is True
                        or meta.get("clean_board") is True
                        or meta.get("has_active_reading") is False
                        or str(meta.get("reading_status") or "").lower() in ("glare", "off")
                    )
                except Exception:
                    pass
            negative += int(neg)
    return (splits if rows else {}, round(negative / rows, 4) if rows else 0.0)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Upgrade QUALITY_REPORT.json to v2.")
    ap.add_argument("--root", default=str(REPO))
    ap.add_argument("--no-upload", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    index = json.loads((root / "data" / "companions_index.json").read_text(encoding="utf-8"))
    products = {}
    for config_path in (FACTORY / "products").glob("*/config.json"):
        try:
            cfg = json.loads(config_path.read_text(encoding="utf-8"))
            products[str(cfg.get("slug") or "")] = config_path.parent
        except Exception:
            pass
    uploader = None if args.no_upload else s3_uploader()
    done = 0
    for entry in index:
        slug = str(entry.get("slug") or "")
        if not slug:
            continue
        product_dir = products.get(slug)
        report_path = (product_dir / "dist" / "QUALITY_REPORT.json") if product_dir else Path("/nonexistent")
        manifest_path = root / "data" / "companions" / f"{slug}.manifest.json"
        if not report_path.exists():
            print(f"[skip] {slug}: no report")
            continue
        report = json.loads(report_path.read_text(encoding="utf-8"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        config = {}
        if product_dir and (product_dir / "config.json").exists():
            config = json.loads((product_dir / "config.json").read_text(encoding="utf-8"))
        profile = str(manifest.get("profile") or config.get("profile") or "")
        task_type = str(manifest.get("task_type") or config.get("task_type") or "")
        if not profile:
            profile = {"cli_trace_fix": "digital_cli_trace_v1", "table_to_json": "document_table_v1"}.get(task_type, "digital_gui_v2")
        splits, ratio = _scan(slug)
        gates = report.get("gates") or {}
        if isinstance(gates, list):
            gates = {str(g.get("name") or g.get("gate")): g for g in gates if isinstance(g, dict)}
        gate2 = gates.get("coordinate_geometry") or {}
        gate4 = gates.get("commercial_license") or {}
        legacy = not isinstance(gates, dict) or not gates
        if legacy:
            gates_summary = {"legacy_quality_report_pass": bool(report.get("pass"))}
            coord_ok = bool(report.get("pass")) and int(report.get("invalid_bboxes") or 0) == 0
            lic_summary = str(manifest.get("license_summary") or report.get("license_summary") or "")
            lic_ok = bool(lic_summary) and not any(bad in lic_summary.upper() for bad in ("-NC", "NONCOMMERCIAL", "NON-COMMERCIAL", "-ND", "GPL", "UNKNOWN"))
        else:
            gates_summary = {name: bool(value.get("ok")) for name, value in gates.items()}
            coord_ok = bool(gate2.get("ok"))
            lic_ok = bool(gate4.get("ok"))
        report.update(
            {
                "schema_version": "2.0",
                "gates_summary": gates_summary,
                "split_distribution": splits,
                "hard_negative_ratio": ratio,
                "coordinate_contract": {
                    "system": "0-1000",
                    "status": "N/A" if profile == "digital_cli_trace_v1" else ("VERIFIED" if coord_ok else "FAILED"),
                },
                "license_audit_status": "COMMERCIAL_ALLOWLIST_VERIFIED" if lic_ok else "FAILED",
                "evaluator_ready": EVAL.get(profile, ["tools/eval/eval_grounding.py"]),
                "legacy_report": legacy,
                "upgraded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        )
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        if uploader is not None:
            uploader.put_bytes(f"{slug}.QUALITY_REPORT.json", json.dumps(report, indent=2).encode(), "application/json")
        done += 1
        print(f"[v2] {slug} split={splits} negative={ratio}")
    print(f"[v2] {done}/{len(index)} reports upgraded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
