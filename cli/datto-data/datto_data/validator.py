"""Schema and coordinate-contract validation for Datto Parquet packs.

pyarrow is an optional dependency: `pip install "datto-data[validate]"`.
The core 17-column contract is shared with tools/factory_v2/schema_contract.py.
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

# Content columns that must never be entirely empty. caption / vlm_messages_json
# are legitimately blank on classification-only packs, so they are excluded.
CONTENT_COLUMNS = [
    "sample_id",
    "dataset_slug",
    "source_url",
    "license",
    "attribution",
    "image_webp",
    "image_sha256",
    "annotations_json",
    "task",
    "split",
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
    strict: bool = False

    @property
    def ok(self) -> bool:
        return all(r.ok for r in self.rules)

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "rows": self.rows,
            "ok": self.ok,
            "strict": self.strict,
            "truncated": self.truncated,
            "rules": [{"rule": r.rule, "ok": r.ok, "detail": r.detail} for r in self.rules],
        }


def _load_pyarrow():
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except Exception as exc:  # pragma: no cover - depends on env
        raise MissingDependency(
            'pyarrow is required for `datto validate`. '
            'Install validation extras: pip install "datto-data[validate]"'
        ) from exc
    return pa, pq


def _type_label(arrow_type: Any) -> str:
    text = str(arrow_type)
    if text.startswith("string") or text.startswith("large_string"):
        return "string"
    if text.startswith("binary") or text.startswith("large_binary"):
        return "binary"
    if text.startswith("int32"):
        return "int32"
    if text.startswith("int64"):
        return "int64"
    if text.startswith("bool"):
        return "bool"
    if text.startswith("float") or text.startswith("double"):
        return "float"
    return text


def _check_non_null_columns(pf, names: list[str]) -> tuple[bool, str]:
    """Use Parquet footer statistics — no full scan needed."""
    counts = {name: 0 for name in names}
    total = 0
    try:
        meta = pf.metadata
        total = int(meta.num_rows)
        schema_names = list(pf.schema_arrow.names)
        for rg in range(meta.num_row_groups):
            group = meta.row_group(rg)
            for col_idx in range(group.num_columns):
                col = group.column(col_idx)
                if col.path_in_schema not in counts:
                    continue
                stats = col.statistics
                if stats is not None and stats.null_count is not None:
                    counts[col.path_in_schema] += int(stats.null_count)
    except Exception:
        return True, "statistics unavailable; skipped"

    empty = [name for name in names if total > 0 and counts.get(name, 0) >= total]
    if empty:
        return False, "entirely null: " + ", ".join(empty)
    return True, "no fully-null content column"


def validate_file(path: str | Path, manifest: dict | None = None, strict: bool = False) -> Report:
    pa, pq = _load_pyarrow()
    path = Path(path)
    report = Report(path=str(path), strict=strict)

    if not path.exists():
        report.rules.append(RuleResult("file_exists", False, f"not found: {path}"))
        return report
    report.rules.append(RuleResult("file_exists", True, str(path)))

    pf = pq.ParquetFile(path)
    report.rows = pf.metadata.num_rows
    names = [f.name for f in pf.schema_arrow]
    cols = set(names)

    # 1) Required columns: the core contract always applies; a manifest may add
    #    extension-profile columns on top.
    manifest_cols = [c.get("name") for c in (manifest or {}).get("columns", []) if isinstance(c, dict)]
    required = list(dict.fromkeys(REQUIRED_COLUMNS + [c for c in manifest_cols if c]))
    missing = [c for c in required if c not in cols]
    report.rules.append(
        RuleResult("required_columns", not missing, "all present" if not missing else "missing: " + ", ".join(missing))
    )

    # 2) Types (loose, cross-version safe).
    expected_types = {"sample_id": "string", "image_webp": "binary", "width": "int32", "height": "int32",
                      "annotation_count": "int32", "split": "string"}
    type_bad = []
    fields = {f.name: _type_label(f.type) for f in pf.schema_arrow}
    for name, want in expected_types.items():
        if name in fields and fields[name] != want:
            type_bad.append(f"{name}: {fields[name]} (want {want})")
    report.rules.append(RuleResult("column_types", not type_bad, "; ".join(type_bad) or "core types match"))

    # 3) No required content column is entirely null.
    null_ok, null_detail = _check_non_null_columns(pf, [c for c in CONTENT_COLUMNS if c in cols])
    report.rules.append(RuleResult("no_all_null_columns", null_ok, null_detail))

    # 4) Row-level contract.
    split_ok, coord_ok, bbox_ok, point_ok, count_ok = True, True, True, True, True
    split_bad: list[str] = []
    coord_bad: list[str] = []
    bbox_bad: list[str] = []
    point_bad: list[str] = []
    count_bad: list[str] = []
    checked = 0
    cap = None if strict else MAX_ROWS_CHECKED

    scan_cols = [c for c in ("sample_id", "split", "annotations_json", "annotation_count", "image_sha256") if c in cols]
    seen_ids: set[str] = set()
    seen_sha: set[str] = set()
    dup_ids = 0
    dup_sha = 0
    split_counts: dict[str, int] = {}

    for batch in pf.iter_batches(batch_size=2000, columns=scan_cols):
        data = batch.to_pydict()
        for i in range(batch.num_rows):
            if cap is not None and checked >= cap:
                report.truncated = True
                break
            checked += 1
            sids = data.get("sample_id")
            sid = sids[i] if sids else None
            if strict:
                if sid in seen_ids:
                    dup_ids += 1
                elif sid:
                    seen_ids.add(str(sid))

            splits_col = data.get("split")
            split = splits_col[i] if splits_col else None
            split_counts[str(split)] = split_counts.get(str(split), 0) + 1
            if split not in VALID_SPLITS:
                split_ok = False
                if len(split_bad) < 3:
                    split_bad.append(f"row {checked}: split={split!r}")

            if strict:
                shas = data.get("image_sha256")
                sha = shas[i] if shas else None
                if sha in seen_sha:
                    dup_sha += 1
                elif sha:
                    seen_sha.add(str(sha))

            ann_col = data.get("annotations_json")
            raw = ann_col[i] if ann_col else "[]"
            try:
                anns = json.loads(raw or "[]")
                if not isinstance(anns, list):
                    raise ValueError("not a list")
            except Exception:
                coord_ok = False
                if len(coord_bad) < 3:
                    coord_bad.append(f"row {checked}: annotations_json is not a JSON list")
                continue

            counts = data.get("annotation_count")
            if counts is not None and counts[i] is not None and int(counts[i]) != len(anns):
                count_ok = False
                if len(count_bad) < 3:
                    count_bad.append(f"row {checked}: count={counts[i]} != {len(anns)}")

            for a in anns:
                if not isinstance(a, dict):
                    coord_ok = False
                    continue
                bbox = a.get("bbox_1000")
                if bbox:
                    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                        bbox_ok = False
                        if len(bbox_bad) < 3:
                            bbox_bad.append(f"row {checked}: bbox shape {bbox!r}")
                    else:
                        try:
                            x1, y1, x2, y2 = [float(v) for v in bbox]
                        except (TypeError, ValueError):
                            bbox_ok = False
                            if len(bbox_bad) < 3:
                                bbox_bad.append(f"row {checked}: bbox not numeric {bbox!r}")
                            continue
                        if not all(COORD_MIN <= v <= COORD_MAX for v in (x1, y1, x2, y2)):
                            bbox_ok = False
                            if len(bbox_bad) < 3:
                                bbox_bad.append(f"row {checked}: bbox out of range {bbox}")
                        elif not (x1 <= x2 and y1 <= y2):
                            bbox_ok = False
                            if len(bbox_bad) < 3:
                                bbox_bad.append(f"row {checked}: bbox inverted {bbox}")
                point = a.get("point_1000")
                if point:
                    if not isinstance(point, (list, tuple)) or len(point) != 2 or not all(
                        isinstance(v, (int, float)) and COORD_MIN <= v <= COORD_MAX for v in point
                    ):
                        point_ok = False
                        if len(point_bad) < 3:
                            point_bad.append(f"row {checked}: point out of range {point!r}")
        if report.truncated:
            break

    report.rules.append(RuleResult("split_values", split_ok, "; ".join(split_bad) or "train/val/test only"))
    report.rules.append(RuleResult("annotations_parse", coord_ok, "; ".join(coord_bad) or "all rows parsed"))
    report.rules.append(RuleResult("bbox_1000_range", bbox_ok, "; ".join(bbox_bad) or f"within [{COORD_MIN}, {COORD_MAX}]"))
    report.rules.append(RuleResult("point_1000_range", point_ok, "; ".join(point_bad) or f"within [{COORD_MIN}, {COORD_MAX}]"))
    report.rules.append(RuleResult("annotation_count_match", count_ok, "; ".join(count_bad) or "counts match annotations"))

    if strict:
        report.rules.append(RuleResult("unique_sample_id", dup_ids == 0, f"{dup_ids} duplicate id(s)"))
        report.rules.append(RuleResult("unique_image_sha256", dup_sha == 0, f"{dup_sha} duplicate image(s)"))
        missing_splits = [s for s in ("train", "val", "test") if split_counts.get(s, 0) == 0]
        coverage_ok = report.rows < 100 or not missing_splits
        report.rules.append(
            RuleResult("split_coverage", coverage_ok, "all three splits present" if coverage_ok else "missing: " + ", ".join(missing_splits))
        )
    return report
