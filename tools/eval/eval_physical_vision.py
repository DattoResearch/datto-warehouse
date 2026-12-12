"""Evaluate Physical Vision v1 packs (025–028) or self-check a pack.

Covers:
  - 025-industrial-panel-gauge-reading: numeric sensor_reading_value within tolerance_pct + unit
  - 026-pcb-hardware-defect-grounding: defect bbox IoU@0.5 + hard-negative rejection
  - 027-egocentric-affordance-keyframes: affordance_points_1000 hit rate + bbox grounding
  - 028-retail-shelf-logistics-dense: dense bbox recall/precision @ IoU 0.5
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as C  # noqa: E402

COLS = [
    "sample_id",
    "dataset_slug",
    "task",
    "annotations_json",
    "physical_domain",
    "sensor_reading_value",
    "sensor_unit",
    "tolerance_pct",
    "affordance_points_1000",
]
def _parse_points(raw) -> list[list[int]]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return []
    if not isinstance(raw, list):
        return []
    pts: list[list[int]] = []
    for item in raw:
        if isinstance(item, dict):
            p = C.point(item.get("point_1000") or [item.get("x"), item.get("y")])
        else:
            p = C.point(item)
        if p and 0 <= p[0] <= 1000 and 0 <= p[1] <= 1000:
            pts.append(p)
    return pts
def _within_tolerance(gt_val: float, pred_val: float, tol_pct: float) -> bool:
    base = abs(gt_val) if abs(gt_val) > 1e-6 else 1.0
    allowed = max(base * (tol_pct / 100.0), 1e-4)
    return abs(pred_val - gt_val) <= allowed
def self_check(pack_path: str | Path) -> dict:
    rows = C.load_parquet_rows(pack_path, COLS)
    total = len(rows)
    valid_boxes = 0
    invalid_boxes = 0
    negatives = 0
    with_sensor = 0
    with_affordance = 0
    domains: dict[str, int] = {}

    for row in rows:
        dom = str(row.get("physical_domain") or "unknown")
        domains[dom] = domains.get(dom, 0) + 1
        anns = C.annotations(row)
        if not anns:
            negatives += 1
        for a in anns:
            b = C.bbox(a.get("bbox_1000"))
            if b is None:
                continue
            if C.valid_box(b):
                valid_boxes += 1
            else:
                invalid_boxes += 1
        val = row.get("sensor_reading_value")
        if val is not None and not (isinstance(val, float) and math.isnan(val)):
            with_sensor += 1
        if _parse_points(row.get("affordance_points_1000")):
            with_affordance += 1

    ok = total > 0 and invalid_boxes == 0
    return {
        "mode": "self_check",
        "evaluator": "physical_vision_v1",
        "pack": str(pack_path),
        "rows": total,
        "valid_boxes": valid_boxes,
        "invalid_boxes": invalid_boxes,
        "hard_negatives": negatives,
        "rows_with_sensor_reading": with_sensor,
        "rows_with_affordance_points": with_affordance,
        "domains": domains,
        "pass": ok,
    }
def evaluate(gt_path: str | Path, preds_path: str | Path, point_radius: float = 50.0) -> dict:
    gt_rows = C.load_parquet_rows(gt_path, COLS)
    pred_map = {str(r.get("sample_id")): r for r in C.read_jsonl(preds_path) if r.get("sample_id") is not None}

    matched = 0
    sensor_total = 0
    sensor_ok = 0
    sensor_unit_ok = 0
    aff_total = 0
    aff_hits = 0
    box_ious: list[float] = []
    box_iou50 = 0
    box_total = 0
    neg_total = 0
    neg_correct = 0

    for row in gt_rows:
        sid = str(row.get("sample_id"))
        pred = pred_map.get(sid)
        if pred is None:
            continue
        matched += 1

        # 1. Sensor reading check (e.g. 025)
        gt_val = row.get("sensor_reading_value")
        if gt_val is not None and not (isinstance(gt_val, float) and math.isnan(gt_val)):
            sensor_total += 1
            tol = row.get("tolerance_pct")
            tol_pct = float(tol) if tol is not None and not (isinstance(tol, float) and math.isnan(tol)) else 5.0
            p_val = pred.get("sensor_reading_value")
            if p_val is not None:
                try:
                    if _within_tolerance(float(gt_val), float(p_val), tol_pct):
                        sensor_ok += 1
                except (TypeError, ValueError):
                    pass
            gt_unit = str(row.get("sensor_unit") or "").strip().lower()
            p_unit = str(pred.get("sensor_unit") or "").strip().lower()
            if not gt_unit or gt_unit == p_unit:
                sensor_unit_ok += 1

        # 2. Affordance points check (e.g. 027)
        gt_pts = _parse_points(row.get("affordance_points_1000"))
        if gt_pts:
            aff_total += 1
            p_pts = _parse_points(pred.get("affordance_points_1000")) or C.pred_points(pred)
            hit = False
            for gp in gt_pts:
                for pp in p_pts:
                    if math.hypot(gp[0] - pp[0], gp[1] - pp[1]) <= point_radius:
                        hit = True
                        break
                if hit:
                    break
            if hit:
                aff_hits += 1

        # 3. Grounding / defect / dense detection + hard-negative check (026, 028, etc.)
        gt_boxes = [b for b in (C.bbox(a.get("bbox_1000")) for a in C.annotations(row)) if C.valid_box(b)]
        p_boxes = [b for b in C.pred_boxes(pred) if C.valid_box(b)]
        if not gt_boxes:
            neg_total += 1
            if not p_boxes:
                neg_correct += 1
        else:
            box_total += 1
            best = max((C.iou(gb, pb) for gb in gt_boxes for pb in p_boxes), default=0.0)
            box_ious.append(best)
            if best >= 0.5:
                box_iou50 += 1

    return {
        "mode": "evaluate",
        "evaluator": "physical_vision_v1",
        "gt_rows": len(gt_rows),
        "matched_predictions": matched,
        "sensor_reading_accuracy": round(sensor_ok / sensor_total, 4) if sensor_total else None,
        "sensor_unit_accuracy": round(sensor_unit_ok / sensor_total, 4) if sensor_total else None,
        "sensor_rows": sensor_total,
        "affordance_point_hit_rate": round(aff_hits / aff_total, 4) if aff_total else None,
        "affordance_rows": aff_total,
        "bbox_iou50_rate": round(box_iou50 / box_total, 4) if box_total else None,
        "bbox_mean_iou": round(sum(box_ious) / len(box_ious), 4) if box_ious else None,
        "bbox_rows": box_total,
        "hard_negative_rejection_rate": round(neg_correct / neg_total, 4) if neg_total else None,
        "hard_negative_rows": neg_total,
    }
def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluate Physical Vision v1 predictions (025–028) or self-check a pack.")
    ap.add_argument("--self-check", help="Parquet path for integrity self-check")
    ap.add_argument("--gt", help="Ground-truth Parquet path")
    ap.add_argument("--preds", help="Predictions JSONL path")
    ap.add_argument("--point-radius", type=float, default=50.0, help="Affordance point hit radius in 0-1000 coords")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    args = ap.parse_args()

    if args.self_check:
        res = self_check(args.self_check)
        print(json.dumps(res, indent=2) if args.json else f"self-check: rows={res['rows']} valid_boxes={res['valid_boxes']} invalid_boxes={res['invalid_boxes']} pass={res['pass']}")
        sys.exit(0 if res["pass"] else 1)

    if args.gt and args.preds:
        res = evaluate(args.gt, args.preds, point_radius=args.point_radius)
        print(json.dumps(res, indent=2) if args.json else res)
        sys.exit(0)

    ap.error("Provide either --self-check <pack.parquet> or both --gt <pack.parquet> and --preds <preds.jsonl>")
if __name__ == "__main__":
    main()
