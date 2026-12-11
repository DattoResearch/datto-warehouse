#!/usr/bin/env python3
"""Reference evaluator for Document / Table-to-JSON packs.

    python tools/eval/eval_document_table.py --self-check pack.parquet
    python tools/eval/eval_document_table.py --gt pack.parquet --preds preds.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import bbox, in_bounds, load_parquet_rows, read_jsonl, valid_box  # noqa: E402


def _cells(row: dict) -> list[dict]:
    try:
        value = json.loads(row.get("table_cells_json") or "[]")
        return [c for c in value if isinstance(c, dict)] if isinstance(value, list) else []
    except Exception:
        return []


def _norm(text) -> str:
    return " ".join(str(text or "").split()).casefold()


def self_check(path: Path) -> dict:
    rows = load_parquet_rows(path, ["sample_id", "table_cells_json", "row_count", "col_count"])
    findings: list[str] = []
    total_cells = 0
    for row in rows:
        sid = row.get("sample_id")
        cells = _cells(row)
        total_cells += len(cells)
        seen = set()
        if not cells:
            findings.append(f"{sid}: no table_cells_json")
        for cell in cells:
            r, c = cell.get("r"), cell.get("c")
            if not isinstance(r, int) or not isinstance(c, int) or r < 0 or c < 0:
                findings.append(f"{sid}: invalid cell coordinate r={r} c={c}")
            if (r, c) in seen:
                findings.append(f"{sid}: duplicate cell ({r},{c})")
            seen.add((r, c))
            if not str(cell.get("text") or "").strip():
                findings.append(f"{sid}: empty cell text ({r},{c})")
            b = bbox(cell.get("bbox_1000"))
            if b is None or not valid_box(b) or not in_bounds(b):
                findings.append(f"{sid}: invalid cell bbox ({r},{c}) {b}")
        if cells:
            max_r = max(int(c.get("r") or 0) for c in cells)
            max_c = max(int(c.get("c") or 0) for c in cells)
            if int(row.get("row_count") or 0) and int(row.get("row_count")) != max_r + 1:
                findings.append(f"{sid}: row_count {row.get('row_count')} != {max_r + 1}")
            if int(row.get("col_count") or 0) and int(row.get("col_count")) != max_c + 1:
                findings.append(f"{sid}: col_count {row.get('col_count')} != {max_c + 1}")
    return {
        "mode": "self_check",
        "file": str(path),
        "rows": len(rows),
        "cells": total_cells,
        "findings": findings[:40],
        "status": "PASS" if not findings else "FAIL",
    }


def evaluate(gt_path: Path, preds_path: Path) -> dict:
    gt_rows = load_parquet_rows(gt_path, ["sample_id", "table_cells_json"])
    gt = {str(r.get("sample_id")): {(int(c.get("r")), int(c.get("c"))): _norm(c.get("text")) for c in _cells(r) if isinstance(c.get("r"), int) and isinstance(c.get("c"), int)} for r in gt_rows}
    preds = {str(r.get("sample_id")): r for r in read_jsonl(preds_path)}
    matched = cell_total = cell_hits = row_hits = 0
    for sid, truth in gt.items():
        rec = preds.get(sid)
        if rec is None:
            continue
        matched += 1
        cells = rec.get("cells") if isinstance(rec.get("cells"), list) else []
        pred = {(int(c.get("r")), int(c.get("c"))): _norm(c.get("text")) for c in cells if isinstance(c, dict) and isinstance(c.get("r"), int) and isinstance(c.get("c"), int)}
        cell_total += len(truth)
        cell_hits += sum(1 for key, value in truth.items() if pred.get(key) == value)
        if pred == truth:
            row_hits += 1
    return {
        "mode": "predictions",
        "gt": str(gt_path),
        "preds": str(preds_path),
        "gt_rows": len(gt),
        "matched_samples": matched,
        "coverage": round(matched / len(gt), 4) if gt else 0.0,
        "exact_cell_match": round(cell_hits / cell_total, 4) if cell_total else 0.0,
        "exact_table_match": round(row_hits / matched, 4) if matched else 0.0,
        "status": "PASS" if matched else "FAIL",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate table-to-JSON predictions or self-check a pack.")
    ap.add_argument("--self-check", default="")
    ap.add_argument("--gt", default="")
    ap.add_argument("--preds", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.self_check:
        result = self_check(Path(args.self_check))
        print(json.dumps(result, indent=2) if args.json else f"{result['status']} rows={result['rows']} cells={result['cells']} findings={len(result['findings'])}")
        return 0 if result["status"] == "PASS" else 1
    if not args.gt or not args.preds:
        ap.error("pass --self-check or both --gt and --preds")
    result = evaluate(Path(args.gt), Path(args.preds))
    print(json.dumps(result, indent=2) if args.json else f"{result['status']} matched={result['matched_samples']} exact_cell={result['exact_cell_match']} exact_table={result['exact_table_match']}")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
