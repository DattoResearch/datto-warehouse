"""Schema and coordinate-contract validation for Datto Parquet packs.

pyarrow is an optional dependency: `pip install "datto-data[validate]"`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = [
    "sample_id",
    "dataset_slug",
    "source_url",
    "license",
    "attribution",
    "kind",
    "image_webp",
    "width",
    "height",
    "image_sha256",
    "annotation_count",
    "annotations_json",
    "caption",
    "task",
    "meta_json",
    "split",
    "vlm_messages_json",
]
VALID_SPLITS = {"train", "val", "test"}
COORD_MIN, COORD_MAX = 0, 1000
MAX_ROWS_CHECKED = 20000


class MissingDependency(RuntimeError):
    pass


@dataclass
class RuleResult:
    rule: str
    ok: bool
    detail: str = ""


@dataclass
class Report:
    path: str
    rows: int = 0
    rules: list[RuleResult] = field(default_factory=list)
    truncated: bool = False

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.rules)

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "rows": self.rows,
            "ok": self.ok,
            "truncated": self.truncated,
            "rules": [{"rule": r.rule, "ok": r.ok, "detail": r.detail} for r in self.rules],
        }


def _load_pyarrow():
    try:
        import pyarrow.parquet as pq  # noqa: F401
    except Exception as exc:  # pragma: no cover - depends on env
        raise MissingDependency(
            "pyarrow is required for `datto validate`. Install it with: pip install \"datto-data[validate]\""
        ) from exc
    return __import__("pyarrow.parquet", fromlist=["parquet"])


def validate_file(path: str | Path, manifest: dict | None = None) -> Report:
    pq = _load_pyarrow()
    path = Path(path)
    report = Report(path=str(path))

    if not path.exists():
        report.rules.append(RuleResult("file_exists", False, f"not found: {path}"))
        return report
    report.rules.append(RuleResult("file_exists", True, str(path)))

    pf = pq.ParquetFile(path)
    report.rows = pf.metadata.num_rows
    names = [f.name for f in pf.schema_arrow]

    required = [c["name"] for c in (manifest or {}).get("columns", [])] or REQUIRED_COLUMNS
    missing = [c for c in required if c not in names]
    report.rules.append(
        RuleResult("required_columns", not missing, "all present" if not missing else "missing: " + ", ".join(missing))
    )

    split_ok, coord_ok, bbox_ok, point_ok, null_ok = True, True, True, True, True
    split_bad: list[str] = []
    coord_bad: list[str] = []
    bbox_bad: list[str] = []
    point_bad: list[str] = []
    null_bad: list[str] = []
    checked = 0

    cols = set(names)
    for batch in pf.iter_batches(batch_size=2000, columns=[c for c in ("sample_id", "split", "annotations_json") if c in cols]):
        data = batch.to_pydict()
        for i in range(batch.num_rows):
            if checked >= MAX_ROWS_CHECKED:
                report.truncated = True
                break
            checked += 1
            sids = data.get("sample_id")
            sid = sids[i] if sids else None
            if sid in (None, ""):
                null_ok = False
                if len(null_bad) < 3:
                    null_bad.append(f"row {checked}: empty sample_id")
            splits_col = data.get("split")
            split = splits_col[i] if splits_col else None
            if split not in VALID_SPLITS:
                split_ok = False
                if len(split_bad) < 3:
                    split_bad.append(f"row {checked}: split={split!r}")
            ann_col = data.get("annotations_json")
            raw = ann_col[i] if ann_col else "[]"
            try:
                anns = json.loads(raw or "[]")
            except Exception:
                coord_ok = False
                if len(coord_bad) < 3:
                    coord_bad.append(f"row {checked}: annotations_json is not valid JSON")
                continue
            for a in anns:
                bbox = a.get("bbox_1000")
                if bbox:
                    if len(bbox) != 4:
                        bbox_ok = False
                    else:
                        x1, y1, x2, y2 = bbox
                        if not all(COORD_MIN <= v <= COORD_MAX for v in bbox):
                            bbox_ok = False
                            if len(bbox_bad) < 3:
                                bbox_bad.append(f"row {checked}: bbox out of range {bbox}")
                        elif not (x1 <= x2 and y1 <= y2):
                            bbox_ok = False
                            if len(bbox_bad) < 3:
                                bbox_bad.append(f"row {checked}: bbox inverted {bbox}")
                point = a.get("point_1000")
                if point:
                    if len(point) != 2 or not all(COORD_MIN <= v <= COORD_MAX for v in point):
                        point_ok = False
                        if len(point_bad) < 3:
                            point_bad.append(f"row {checked}: point out of range {point}")
        if report.truncated:
            break

    report.rules.append(RuleResult("split_values", split_ok, "; ".join(split_bad) or "train/val/test only"))
    report.rules.append(RuleResult("sample_id_present", null_ok, "; ".join(null_bad) or "no nulls"))
    report.rules.append(RuleResult("annotations_parse", coord_ok, "; ".join(coord_bad) or "all rows parsed"))
    report.rules.append(RuleResult("bbox_1000_range", bbox_ok, "; ".join(bbox_bad) or f"within [{COORD_MIN}, {COORD_MAX}]"))
    report.rules.append(RuleResult("point_1000_range", point_ok, "; ".join(point_bad) or f"within [{COORD_MIN}, {COORD_MAX}]"))
    return report
