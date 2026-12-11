"""Universal schema contract for Datto packs.

The core 17 columns are byte-compatible with every existing pack. Extension
profiles are additive: a pack either uses the core contract or core + one
profile, never a different base schema.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Iterable

# name, arrow type, description
CORE_COLUMNS: list[tuple[str, str, str]] = [
    ("sample_id", "string", "stable unique row id"),
    ("dataset_slug", "string", "pack slug this row belongs to"),
    ("source_url", "string", "public origin of the page / image / render"),
    ("license", "string", "source license (CC0 / PD / CC-BY / MIT / …)"),
    ("attribution", "string", "attribution text kept from the source"),
    ("kind", "string", "`ui` | `image` | `doc` | `text`"),
    ("image_webp", "binary", "WebP image bytes (longest edge <= 1024 px)"),
    ("width", "int32", "image width in pixels"),
    ("height", "int32", "image height in pixels"),
    ("image_sha256", "string", "sha256 of image_webp (dedupe key)"),
    ("annotation_count", "int32", "number of annotations in this row"),
    ("annotations_json", "string", "JSON list of annotations (bbox_1000, point_1000, instruction, …)"),
    ("caption", "string", "short factual caption in natural language"),
    ("task", "string", "natural-language task instruction for the row"),
    ("meta_json", "string", "task metadata (structured_extraction, qa_pairs, taxonomy, …)"),
    ("split", "string", "train / val / test (group-safe)"),
    ("vlm_messages_json", "string", "ready-to-use VLM turns using <point>[[x,y]]</point> <box>[[x1,y1,x2,y2]]</box>"),
]

PROFILES: dict[str, list[tuple[str, str, str]]] = {
    "core": [],
    "digital_gui_v2": [
        ("bbox_px", "string", "JSON list [x1,y1,x2,y2] in native pixels"),
        ("viewport_w", "int32", "viewport width used for the capture"),
        ("viewport_h", "int32", "viewport height used for the capture"),
        ("element_role", "string", "ARIA/UI role of the target element"),
        ("is_negative", "bool", "true when the row shows a state with no valid target"),
        ("ui_state", "string", "default | modal-open | error | disabled"),
        ("recovery_action", "string", "natural-language recovery step for error/disabled states"),
    ],
    "digital_cli_trace_v1": [
        ("shell_type", "string", "bash | zsh | powershell | cmd"),
        ("error_stderr", "string", "captured stderr for the failing command"),
        ("fix_command", "string", "command that resolves the failure"),
        ("exit_code_before", "int32", "exit code before the fix"),
        ("exit_code_after", "int32", "exit code after the fix"),
    ],
    "physical_vision_v1": [
        ("physical_domain", "string", "industrial | robotics | logistics | iot"),
        ("sensor_reading_value", "float", "numeric sensor / gauge value"),
        ("sensor_unit", "string", "unit for the reading (bar, °C, mm, …)"),
        ("tolerance_pct", "float", "acceptable tolerance in percent"),
        ("affordance_points_1000", "string", "JSON list of [x,y] interaction points (0-1000)"),
        ("capture_source_license", "string", "license of the capture, when different from the image"),
    ],
    "document_table_v1": [
        ("table_cells_json", "string", "JSON list of {r,c,text,bbox_1000} for each cell"),
        ("row_count", "int32", "number of table rows"),
        ("col_count", "int32", "number of table columns"),
    ],
}

PROFILE_ALIASES = {
    "": "core",
    "core": "core",
    "digital": "digital_gui_v2",
    "gui": "digital_gui_v2",
    "digital_gui": "digital_gui_v2",
    "cli": "digital_cli_trace_v1",
    "physical": "physical_vision_v1",
    "table": "document_table_v1",
    "document_table": "document_table_v1",
}

CONTENT_COLUMNS = (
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
)

VALID_SPLITS = {"train", "val", "test"}


def resolve_profile(profile: str | None) -> str:
    key = (profile or "core").strip().lower()
    key = PROFILE_ALIASES.get(key, key)
    if key not in PROFILES:
        raise ValueError(f"unknown profile '{profile}'. Choose from: {', '.join(sorted(PROFILES))}")
    return key


def columns_for_profile(profile: str = "core") -> list[dict]:
    profile = resolve_profile(profile)
    out = [{"name": n, "type": t, "description": d, "profile": "core"} for n, t, d in CORE_COLUMNS]
    out += [{"name": n, "type": t, "description": d, "profile": profile} for n, t, d in PROFILES[profile]]
    return out


def column_names(profile: str = "core") -> list[str]:
    return [c["name"] for c in columns_for_profile(profile)]


def arrow_schema(profile: str = "core"):
    """Build the pyarrow schema (lazy import so the module has no hard dep)."""
    import pyarrow as pa

    type_map = {
        "string": pa.string(),
        "binary": pa.binary(),
        "int32": pa.int32(),
        "bool": pa.bool_(),
        "float": pa.float32(),
    }
    fields = []
    for name, kind, _desc in CORE_COLUMNS + PROFILES[resolve_profile(profile)]:
        fields.append(pa.field(name, type_map[kind]))
    return pa.schema(fields)


def _arrow_type_label(arrow_type: Any) -> str:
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


@dataclass
class ContractReport:
    profile: str
    rows: int = 0
    columns: list[str] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_dict(self) -> dict:
        return {
            "profile": self.profile,
            "rows": self.rows,
            "columns": self.columns,
            "ok": self.ok,
            "findings": self.findings,
        }


def _column_values(table: Any, name: str) -> list:
    if hasattr(table, "column"):
        return table.column(name).to_pylist()
    if hasattr(table, "columns"):
        series = table[name]
        return series.tolist() if hasattr(series, "tolist") else list(series)
    raise TypeError("expected a pyarrow Table / RecordBatch or a pandas DataFrame")


def _schema_of(table: Any):
    if hasattr(table, "schema") and hasattr(table.schema, "__iter__"):
        return {f.name: _arrow_type_label(f.type) for f in table.schema}
    if hasattr(table, "dtypes"):
        mapping = {
            "object": "string",
            "string": "string",
            "int32": "int32",
            "int64": "int64",
            "bool": "bool",
            "bool[pyarrow]": "bool",
            "float32": "float",
            "float64": "float",
            "double": "float",
        }
        return {str(name): mapping.get(str(dtype), str(dtype)) for name, dtype in table.dtypes.items()}
    raise TypeError("expected a pyarrow Table / RecordBatch or a pandas DataFrame")


def validate_dataframe_against_profile(table: Any, profile: str = "core") -> ContractReport:
    """Gate 1 helper: columns, types, and all-null content columns."""
    profile = resolve_profile(profile)
    report = ContractReport(profile=profile)
    report.rows = int(getattr(table, "num_rows", len(table) if hasattr(table, "__len__") else 0))
    names = set(_schema_of(table))
    expected = CORE_COLUMNS + PROFILES[profile]

    missing = [name for name, _kind, _desc in expected if name not in names]
    if missing:
        report.findings.append("missing columns: " + ", ".join(missing))

    types = _schema_of(table)
    for name, kind, _desc in expected:
        if name not in names:
            continue
        actual = types.get(name, "")
        if kind == "int32":
            if actual not in ("int32", "int64"):
                report.findings.append(f"{name}: {actual} (want int32)")
        elif kind == "float":
            if actual not in ("float", "double", "int32", "int64"):
                report.findings.append(f"{name}: {actual} (want float)")
        elif actual != kind:
            report.findings.append(f"{name}: {actual} (want {kind})")

    present = [name for name in CONTENT_COLUMNS if name in names]
    for name in present:
        try:
            values = _column_values(table, name)
        except Exception:
            continue
        if report.rows and values and all(v is None or v == "" for v in values):
            report.findings.append(f"{name}: entirely empty")
    report.columns = sorted(names)
    return report


def annotation_list(raw: str | None) -> list[dict]:
    try:
        data = json.loads(raw or "[]")
        return [a for a in data if isinstance(a, dict)] if isinstance(data, list) else []
    except Exception:
        return []


def iter_annotations(values: Iterable[str | None]):
    for raw in values:
        yield from annotation_list(raw)
