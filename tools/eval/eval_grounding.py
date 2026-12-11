#!/usr/bin/env python3
"""Reference evaluator for GUI / Physical Vision packs (0-1000 coords).

Self-check:
    python tools/eval/eval_grounding.py --self-check pack.parquet

Prediction evaluation:
    python tools/eval/eval_grounding.py --gt pack.parquet --preds preds.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    annotations,
    bbox,
    in_bounds,
    iou,
    load_parquet_rows,
    median,
    point,
    point_in,
    pred_boxes,
    pred_points,
    read_jsonl,
    valid_box,
)


def self_check(path: Path) -> dict:
    rows = load_parquet_rows(path, ["sample_id", "annotations_json", "split"])
    findings: list[str] = []
    boxes: list[list[int]] = []
    points: list[list[int]] = []
    point_checks = point_hits = 0
    split_counts: dict[str, int] = {}
    for row in rows:
        split = str(row.get("split") or "")
        split_counts[split] = split_counts.get(split, 0) + 1
        for a in annotations(row):
            b = bbox(a.get("bbox_1000"))
            if b is None:
                findings.append(f"{row.get('sample_id')}: annotation without bbox_1000")
                continue
            if not valid_box(b):
                findings.append(f"{row.get('sample_id')}: invalid bbox_1000 {b}")
            boxes.append(b)
            p = point(a.get("point_1000"))
            if p is not None:
                if not in_bounds(p):
                    findings.append(f"{row.get('sample_id')}: point out of bounds {p}")
                points.append(p)
                if valid_box(b):
                    point_checks += 1
                    if point_in(b, p):
                        point_hits += 1
    areas = [max(0, b[2] - b[0]) * max(0, b[3] - b[1]) / 10000 for b in boxes]
    ratios = [(b[2] - b[0]) / (b[3] - b[1]) if b[3] != b[1] else 0 for b in boxes]
    return {
        "mode": "self_check",
        "file": str(path),
        "rows": len(rows),
        "annotations": len(boxes),
        "split_distribution": split_counts,
        "coordinate_contract": {
            "system": "0-1000",
            "out_of_bounds": sum(1 for b in boxes if not in_bounds(b)) + sum(1 for p in points if not in_bounds(p)),
            "invalid_boxes": sum(1 for b in boxes if not valid_box(b)),
            "point_checks": point_checks,
            "point_in_bbox_accuracy": round(point_hits / point_checks, 4) if point_checks else None,
            "bbox_area_pct_median": round(median(areas), 4),
            "aspect_ratio_median": round(median(ratios), 4),
            "min_area_pct": round(min(areas), 4) if areas else None,
            "max_area_pct": round(max(areas), 4) if areas else None,
        },
        "findings": findings[:40],
        "status": "PASS" if not findings else "FAIL",
    }


def evaluate(gt_path: Path, preds_path: Path) -> dict:
    gt_rows = load_parquet_rows(gt_path, ["sample_id", "annotations_json"])
    gt = {str(r.get("sample_id")): [b for b in (bbox(a.get("bbox_1000")) for a in annotations(r)) if b] for r in gt_rows}
    preds = {str(r.get("sample_id")): r for r in read_jsonl(preds_path)}
    matched = point_total = point_hits = 0
    iou50 = iou75 = 0
    per_sample = []
    for sid, gt_boxes in gt.items():
        rec = preds.get(sid)
        if rec is None:
            continue
        matched += 1
        pboxes = pred_boxes(rec)
        ppoints = pred_points(rec)
        best = max((iou(pb, gb) for pb in pboxes for gb in gt_boxes), default=0.0)
        if best >= 0.5:
            iou50 += 1
        if best >= 0.75:
            iou75 += 1
        if ppoints and gt_boxes:
            point_total += len(ppoints)
            point_hits += sum(1 for p in ppoints if any(point_in(gb, p) for gb in gt_boxes))
        per_sample.append({"sample_id": sid, "best_iou": round(best, 4), "pred_boxes": len(pboxes), "pred_points": len(ppoints)})
    return {
        "mode": "predictions",
        "gt": str(gt_path),
        "preds": str(preds_path),
        "gt_rows": len(gt),
        "matched_samples": matched,
        "coverage": round(matched / len(gt), 4) if gt else 0.0,
        "point_in_bbox_accuracy": round(point_hits / point_total, 4) if point_total else None,
        "iou_at_0_5": round(iou50 / matched, 4) if matched else 0.0,
        "iou_at_0_75": round(iou75 / matched, 4) if matched else 0.0,
        "evaluated_samples": per_sample[:1000],
        "status": "PASS" if matched else "FAIL",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate GUI/Physical grounding predictions or self-check a pack.")
    ap.add_argument("--self-check", default="")
    ap.add_argument("--gt", default="")
    ap.add_argument("--preds", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.self_check:
        result = self_check(Path(args.self_check))
        print(json.dumps(result, indent=2) if args.json else f"{result['status']} rows={result['rows']} annotations={result['annotations']} findings={len(result['findings'])}")
        return 0 if result["status"] == "PASS" else 1
    if not args.gt or not args.preds:
        ap.error("pass --self-check or both --gt and --preds")
    result = evaluate(Path(args.gt), Path(args.preds))
    print(json.dumps(result, indent=2) if args.json else f"{result['status']} matched={result['matched_samples']} point={result['point_in_bbox_accuracy']} iou50={result['iou_at_0_5']} iou75={result['iou_at_0_75']}")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
