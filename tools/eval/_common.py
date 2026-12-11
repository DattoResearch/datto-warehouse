"""Shared helpers for the Datto reference evaluators (stdlib + pyarrow only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable


def load_parquet_rows(path: str | Path, columns: list[str] | None = None) -> list[dict]:
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(str(path))
    names = set(pf.schema_arrow.names)
    cols = [c for c in (columns or []) if c in names] or None
    rows: list[dict] = []
    for batch in pf.iter_batches(batch_size=512, columns=cols):
        rows.extend(batch.to_pylist())
    return rows


def annotations(row: dict) -> list[dict]:
    try:
        value = json.loads(row.get("annotations_json") or "[]")
        return [a for a in value if isinstance(a, dict)] if isinstance(value, list) else []
    except Exception:
        return []


def bbox(value) -> list[int] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        out = [int(round(float(v))) for v in value]
    except (TypeError, ValueError):
        return None
    return out


def point(value) -> list[int] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    try:
        return [int(round(float(v))) for v in value]
    except (TypeError, ValueError):
        return None


def in_bounds(box: list[int] | None) -> bool:
    return bool(box) and all(0 <= v <= 1000 for v in box)


def valid_box(box: list[int] | None) -> bool:
    if not in_bounds(box) or box is None:
        return False
    return box[0] <= box[2] and box[1] <= box[3] and box[2] > box[0] and box[3] > box[1]


def iou(a: list[int], b: list[int]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    inter = (x2 - x1) * (y2 - y1)
    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union else 0.0


def point_in(box: list[int], pt: list[int]) -> bool:
    return box[0] <= pt[0] <= box[2] and box[1] <= pt[1] <= box[3]


def read_jsonl(path: str | Path) -> list[dict]:
    out = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            out.append(value)
    return out


def pred_boxes(rec: dict) -> list[list[int]]:
    values = rec.get("predictions")
    if isinstance(values, list):
        boxes = []
        for value in values:
            if isinstance(value, dict):
                b = bbox(value.get("bbox_1000"))
            else:
                b = bbox(value)
            if b:
                boxes.append(b)
        return boxes
    b = bbox(rec.get("bbox_1000") or rec.get("pred_bbox_1000"))
    return [b] if b else []


def pred_points(rec: dict) -> list[list[int]]:
    values = rec.get("predictions")
    if isinstance(values, list):
        points = []
        for value in values:
            if isinstance(value, dict):
                p = point(value.get("point_1000"))
            else:
                p = point(value)
            if p:
                points.append(p)
        return points
    p = point(rec.get("point_1000") or rec.get("pred_point_1000"))
    return [p] if p else []


def median(values: Iterable[float]) -> float:
    values = sorted(values)
    if not values:
        return 0.0
    mid = len(values) // 2
    return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2
