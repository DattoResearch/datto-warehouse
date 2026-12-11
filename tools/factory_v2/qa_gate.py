"""Five-gate automated QA for Datto packs.

Gate 1  schema & type integrity (core + selected extension profile)
Gate 2  coordinate & geometry sanity (0-1000, no inverted boxes)
Gate 3  exact SHA-256 + perceptual dHash dedupe and split leakage
Gate 4  strict commercial license allowlist
Gate 5  QUALITY_REPORT.json + LICENSE_AUDIT.csv artifacts

Usage
    python tools/factory_v2/qa_gate.py --parquet pack.parquet --slug my-pack --out ./qa
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

try:
    from .schema_contract import (
        CONTENT_COLUMNS,
        CORE_COLUMNS,
        PROFILES,
        VALID_SPLITS,
        annotation_list,
        arrow_schema,
        resolve_profile,
        validate_dataframe_against_profile,
    )
except ImportError:  # direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from schema_contract import (  # type: ignore
        CONTENT_COLUMNS,
        CORE_COLUMNS,
        PROFILES,
        VALID_SPLITS,
        annotation_list,
        arrow_schema,
        resolve_profile,
        validate_dataframe_against_profile,
    )

ALLOWED_LICENSES = {
    "CC0-1.0",
    "PUBLIC DOMAIN",
    "CC-BY-4.0",
    "CC-BY-3.0",
    "MIT",
    "APACHE-2.0",
    "BSD-3-CLAUSE",
    "DATTO-ORIGINAL-CAPTURE",
}

LICENSE_ALIASES = {
    "CC0": "CC0-1.0",
    "CC0 1.0": "CC0-1.0",
    "CC-0": "CC0-1.0",
    "PD": "PUBLIC DOMAIN",
    "PUBLIC-DOMAIN": "PUBLIC DOMAIN",
    "PUBLIC DOMAIN": "PUBLIC DOMAIN",
    "CC BY 4.0": "CC-BY-4.0",
    "CC-BY 4.0": "CC-BY-4.0",
    "CC BY 3.0": "CC-BY-3.0",
    "CC-BY 3.0": "CC-BY-3.0",
    "APACHE 2.0": "APACHE-2.0",
    "APACHE-2": "APACHE-2.0",
    "BSD 3-CLAUSE": "BSD-3-CLAUSE",
    "BSD-3": "BSD-3-CLAUSE",
    "DATTO ORIGINAL CAPTURE": "DATTO-ORIGINAL-CAPTURE",
}

BAD_LICENSE_MARKERS = ("-NC", "NONCOMMERCIAL", "NON-COMMERCIAL", "-ND", "NO-DERIV", "GPL", "UNKNOWN")


def normalize_license(value: str | None) -> str:
    text = str(value or "").strip().upper().replace("_", "-")
    text = " ".join(text.split())
    text = LICENSE_ALIASES.get(text, text)
    return text


def license_ok(value: str | None) -> tuple[bool, str]:
    raw = str(value or "").strip()
    if not raw:
        return False, "empty"
    norm = normalize_license(raw)
    if any(marker in norm for marker in BAD_LICENSE_MARKERS):
        return False, f"restricted ({raw[:60]})"
    if norm not in ALLOWED_LICENSES:
        return False, f"not in allowlist ({raw[:60]})"
    return True, norm


@dataclass
class GateResult:
    gate: int
    name: str
    ok: bool
    findings: list[str] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "gate": self.gate,
            "name": self.name,
            "ok": self.ok,
            "findings": self.findings,
            "stats": self.stats,
        }


@dataclass
class QAReport:
    slug: str
    profile: str
    rows: int
    gates: list[GateResult]
    generated_at: str
    license_summary: str = ""
    artifacts: dict[str, str] = field(default_factory=dict)
    split_distribution: dict[str, int] = field(default_factory=dict)
    hard_negative_ratio: float = 0.0
    coordinate_contract: str = ""
    evaluator_ready: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(g.ok for g in self.gates)

    def as_dict(self) -> dict:
        return {
            "slug": self.slug,
            "profile": self.profile,
            "rows": self.rows,
            "pass": self.ok,
            "generated_at": self.generated_at,
            "license_summary": self.license_summary,
            "gates": [g.as_dict() for g in self.gates],
            "artifacts": self.artifacts,
        }

    def quality_report(self) -> dict:
        findings = [f for gate in self.gates for f in gate.findings]
        gate2 = next((g for g in self.gates if g.gate == 2), None)
        gate4 = next((g for g in self.gates if g.gate == 4), None)
        return {
            "schema_version": "2.0",
            "slug": self.slug,
            "profile": self.profile,
            "rows": self.rows,
            "pass": self.ok,
            "generated_at": self.generated_at,
            "license_summary": self.license_summary,
            "gates": {g.name: {"ok": g.ok, "findings": g.findings} for g in self.gates},
            "gates_summary": {f"gate_{g.gate}_{g.name}": g.ok for g in self.gates},
            "split_distribution": self.split_distribution,
            "hard_negative_ratio": self.hard_negative_ratio,
            "coordinate_contract": {
                "system": "0-1000",
                "status": "N/A" if self.profile == "digital_cli_trace_v1" else ("VERIFIED" if gate2 and gate2.ok else "FAILED"),
            },
            "license_audit_status": "COMMERCIAL_ALLOWLIST_VERIFIED" if gate4 and gate4.ok else "FAILED",
            "evaluator_ready": self.evaluator_ready,
            "stats": {g.name: g.stats for g in self.gates},
            "findings": findings,
        }


def _dhash(image_bytes: bytes, size: int = 8) -> int | None:
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(image_bytes)).convert("L").resize((size + 1, size), Image.LANCZOS)
        if hasattr(im, "get_flattened_data"):
            pixels = list(im.get_flattened_data())
        else:  # Pillow < 12
            pixels = list(im.getdata())
        bits = 0
        for row in range(size):
            offset = row * (size + 1)
            for col in range(size):
                bits = (bits << 1) | (1 if pixels[offset + col] > pixels[offset + col + 1] else 0)
        return bits
    except Exception:
        return None


def _hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


class _Source:
    """Uniform access to a Parquet file or an in-memory Arrow table."""

    def __init__(self, source: Any):
        self.handle = None
        if isinstance(source, (str, Path)):
            import pyarrow.parquet as pq

            self.handle = pq.ParquetFile(str(source))
            self.schema = self.handle.schema_arrow
            self.num_rows = int(self.handle.metadata.num_rows)
            self._iter = self.handle.iter_batches
        else:
            if hasattr(source, "to_batches"):
                table = source
            else:
                import pyarrow as pa

                table = pa.Table.from_pandas(source, preserve_index=False)
            self.table = table
            self.schema = table.schema
            self.num_rows = int(table.num_rows)
            self._iter = lambda batch_size, columns: table.select(columns).to_batches(max_chunksize=batch_size)

    def batches(self, batch_size: int, columns: list[str] | None = None):
        names = [f.name for f in self.schema]
        cols = [c for c in (columns or names) if c in names]
        return self._iter(batch_size=batch_size, columns=cols)

    def names(self) -> list[str]:
        return [f.name for f in self.schema]

    def null_counts(self) -> dict[str, int]:
        if self.handle is None:
            counts = {}
            for name in CONTENT_COLUMNS:
                if name in self.names():
                    values = self.table.column(name).to_pylist()
                    counts[name] = sum(1 for v in values if v is None or v == "")
            return counts
        counts = {name: 0 for name in CONTENT_COLUMNS if name in self.names()}
        meta = self.handle.metadata
        for rg in range(meta.num_row_groups):
            group = meta.row_group(rg)
            for idx in range(group.num_columns):
                col = group.column(idx)
                if col.path_in_schema in counts and col.statistics is not None and col.statistics.null_count is not None:
                    counts[col.path_in_schema] += int(col.statistics.null_count)
        return counts


def _type_label(arrow_type: Any) -> str:
    text = str(arrow_type)
    if text.startswith(("string", "large_string")):
        return "string"
    if text.startswith(("binary", "large_binary")):
        return "binary"
    if text.startswith("int32"):
        return "int32"
    if text.startswith("int64"):
        return "int64"
    if text.startswith("bool"):
        return "bool"
    if text.startswith(("float", "double")):
        return "float"
    return text


def gate_schema(src: _Source, profile: str) -> GateResult:
    names = set(src.names())
    expected = [(n, t) for n, t, _ in CORE_COLUMNS]
    expected += [(n, t) for n, t, _ in PROFILES[resolve_profile(profile)]]
    findings = []
    for name, kind in expected:
        if name not in names:
            findings.append(f"missing column: {name}")
    types = {f.name: _type_label(f.type) for f in src.schema}
    for name, kind in expected:
        if name not in types:
            continue
        actual = types[name]
        if kind == "int32" and actual not in ("int32", "int64"):
            findings.append(f"{name}: {actual} (want int32)")
        elif kind == "float" and actual not in ("float", "double", "int32", "int64"):
            findings.append(f"{name}: {actual} (want float)")
        elif kind not in ("int32", "float") and actual != kind:
            findings.append(f"{name}: {actual} (want {kind})")
    if src.num_rows == 0:
        findings.append("empty dataset (0 rows)")
    nulls = src.null_counts()
    for name, count in nulls.items():
        if src.num_rows and count >= src.num_rows:
            findings.append(f"{name}: entirely null")
    return GateResult(1, "schema_type_integrity", not findings, findings, {"columns": len(names), "rows": src.num_rows})


def _valid_box(box: Any) -> bool:
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return False
    try:
        x1, y1, x2, y2 = [float(v) for v in box]
    except (TypeError, ValueError):
        return False
    return all(0 <= v <= 1000 for v in (x1, y1, x2, y2)) and x1 <= x2 and y1 <= y2


def _valid_point(point: Any) -> bool:
    if not isinstance(point, (list, tuple)) or len(point) != 2:
        return False
    try:
        return all(0 <= float(v) <= 1000 for v in point)
    except (TypeError, ValueError):
        return False


def gate_geometry(src: _Source, profile: str, batch_size: int = 500) -> GateResult:
    names = set(src.names())
    cols = [c for c in ("annotations_json", "width", "height", "bbox_px", "affordance_points_1000") if c in names]
    bad_box = bad_point = bad_px = bad_affordance = bad_count = 0
    total_annotations = 0
    examples: list[str] = []
    checked = 0
    for batch in src.batches(batch_size, cols):
        data = batch.to_pydict()
        for i in range(batch.num_rows):
            checked += 1
            for ann in annotation_list((data.get("annotations_json") or [""])[i] if data.get("annotations_json") else "[]"):
                total_annotations += 1
                box = ann.get("bbox_1000")
                if box is not None and not _valid_box(box):
                    bad_box += 1
                    if len(examples) < 5:
                        examples.append(f"row {checked}: bbox_1000={box}")
                point = ann.get("point_1000")
                if point is not None and not _valid_point(point):
                    bad_point += 1
                    if len(examples) < 5:
                        examples.append(f"row {checked}: point_1000={point}")
                if ann.get("point_1000") and ann.get("bbox_1000") and _valid_box(ann["bbox_1000"]):
                    x1, y1, x2, y2 = ann["bbox_1000"]
                    px, py = ann["point_1000"]
                    if not (x1 <= px <= x2 and y1 <= py <= y2):
                        bad_point += 1
                        if len(examples) < 5:
                            examples.append(f"row {checked}: point outside its bbox")
            if "bbox_px" in data:
                raw = data["bbox_px"][i]
                if raw:
                    try:
                        box = json.loads(raw) if isinstance(raw, str) else raw
                    except Exception:
                        box = None
                    if not isinstance(box, (list, tuple)) or len(box) != 4 or not all(
                        isinstance(v, (int, float)) and v >= 0 for v in box
                    ):
                        bad_px += 1
            if "affordance_points_1000" in data:
                raw = data["affordance_points_1000"][i]
                if raw:
                    try:
                        points = json.loads(raw) if isinstance(raw, str) else raw
                    except Exception:
                        points = None
                    if not isinstance(points, list) or not all(_valid_point(p) for p in points):
                        bad_affordance += 1
    findings = []
    if bad_box:
        findings.append(f"{bad_box} invalid bbox_1000")
    if bad_point:
        findings.append(f"{bad_point} invalid point_1000")
    if bad_px:
        findings.append(f"{bad_px} invalid bbox_px")
    if bad_affordance:
        findings.append(f"{bad_affordance} invalid affordance_points_1000")
    findings.extend(examples)
    return GateResult(
        2,
        "coordinate_geometry",
        not findings,
        findings,
        {"checked_rows": checked, "annotations": total_annotations, "bad_bbox": bad_box, "bad_point": bad_point,
         "bad_bbox_px": bad_px, "bad_affordance": bad_affordance},
    )


def gate_dedupe(src: _Source, perceptual_limit: int = 20000, batch_size: int = 200) -> GateResult:
    names = set(src.names())
    cols = [c for c in ("split", "image_sha256", "image_webp", "source_url", "kind") if c in names]
    sha_splits: dict[str, set[str]] = {}
    url_splits: dict[str, set[str]] = {}
    dhash_splits: dict[int, set[str]] = {}
    dhash_buckets: dict[int, list[tuple[int, str]]] = {}
    exact_dup = 0
    perceptual_dup = 0
    cross_exact: set[str] = set()
    cross_perceptual: set[str] = set()
    cross_perceptual_pairs = 0
    group_leak: set[str] = set()
    covered = 0
    checked = 0
    perceptual_skipped = 0
    perceptual_available = True

    for batch in src.batches(batch_size, cols):
        data = batch.to_pydict()
        splits = data.get("split") or [""] * batch.num_rows
        shas = data.get("image_sha256") or [""] * batch.num_rows
        urls = data.get("source_url") or [""] * batch.num_rows
        images = data.get("image_webp") or [None] * batch.num_rows
        kinds = data.get("kind") or [""] * batch.num_rows
        for i in range(batch.num_rows):
            checked += 1
            split = str(splits[i] or "")
            sha = str(shas[i] or "")
            url = str(urls[i] or "")
            if sha:
                prior = sha_splits.setdefault(sha, set())
                if split and split in prior:
                    exact_dup += 1
                if split:
                    prior.add(split)
            if url and split:
                url_splits.setdefault(url, set()).add(split)
            if checked > perceptual_limit:
                continue
            # Perceptual leakage is enforced for photographic packs (kind=image).
            # UI/form/document captures are synthetic template variants: their
            # exact SHA-256 and source group are the dedupe contract, otherwise
            # every legitimate layout variant would look like a leak.
            kind = str(kinds[i] or "").lower()
            if kind and kind not in ("image", "photo"):
                perceptual_skipped += 1
                continue
            image = images[i]
            if not image:
                continue
            digest = _dhash(image)
            if digest is None:
                perceptual_available = False
                continue
            covered += 1
            prior = dhash_splits.setdefault(digest, set())
            if split and split in prior:
                perceptual_dup += 1
            if split:
                prior.add(split)
            bucket = digest >> 48
            for other, other_split in dhash_buckets.setdefault(bucket, []):
                if other_split != split and _hamming(digest, other) <= 5:
                    cross_perceptual.add(f"{split}~{other_split}")
                    cross_perceptual_pairs += 1
            dhash_buckets.setdefault(bucket, []).append((digest, split))

    for sha, splits in sha_splits.items():
        if "train" in splits and ({"val", "test"} & splits):
            cross_exact.add(sha)
    for url, splits in url_splits.items():
        if "train" in splits and ({"val", "test"} & splits):
            group_leak.add(url)

    findings = []
    if cross_exact:
        findings.append(f"{len(cross_exact)} identical image(s) leak across train and val/test")
    if cross_perceptual_pairs:
        findings.append(f"{cross_perceptual_pairs} near-duplicate pair(s) leak across splits")
    if group_leak:
        findings.append(f"{len(group_leak)} source_url group(s) leak across train and val/test")
    return GateResult(
        3,
        "dedupe_and_split_leakage",
        not findings,
        findings,
        {
            "rows_checked": checked,
            "perceptual_rows": covered,
            "perceptual_skipped": perceptual_skipped,
            "perceptual_limit": perceptual_limit,
            "perceptual_available": perceptual_available,
            "duplicate_exact_within_split": exact_dup,
            "duplicate_perceptual_within_split": perceptual_dup,
            "cross_split_exact": len(cross_exact),
            "cross_split_perceptual": len(cross_perceptual),
            "cross_split_perceptual_pairs": cross_perceptual_pairs,
            "cross_split_groups": len(group_leak),
        },
    )


def gate_license(src: _Source, profile: str, batch_size: int = 1000) -> GateResult:
    names = set(src.names())
    cols = [c for c in ("license", "source_url", "attribution", "capture_source_license") if c in names]
    counts: dict[str, int] = {}
    by_source: dict[tuple[str, str], int] = {}
    attribution_sample: dict[str, str] = {}
    bad: list[str] = []
    checked = 0
    for batch in src.batches(batch_size, cols):
        data = batch.to_pydict()
        licenses = data.get("license") or [""] * batch.num_rows
        urls = data.get("source_url") or [""] * batch.num_rows
        attribution = data.get("attribution") or [""] * batch.num_rows
        capture = data.get("capture_source_license") or [None] * batch.num_rows
        for i in range(batch.num_rows):
            checked += 1
            raw = licenses[i]
            ok, norm = license_ok(raw)
            if not ok:
                if len(bad) < 8:
                    bad.append(f"row {checked}: {norm}")
                continue
            counts[norm] = counts.get(norm, 0) + 1
            url = str(urls[i] or "")
            host = url.split("/")[2] if "//" in url else "local"
            by_source[(norm, host)] = by_source.get((norm, host), 0) + 1
            attribution_sample.setdefault(norm, str(attribution[i] or "")[:160])
            if capture[i]:
                ok2, norm2 = license_ok(capture[i])
                if not ok2:
                    if len(bad) < 8:
                        bad.append(f"row {checked}: capture_source_license {norm2}")
                else:
                    counts[norm2] = counts.get(norm2, 0) + 1
    findings = list(bad)
    if checked == 0:
        findings.append("no rows to audit")
    summary = ", ".join(f"{k} ({v:,})" for k, v in sorted(counts.items()))
    return GateResult(
        4,
        "commercial_license",
        not findings,
        findings,
        {"checked_rows": checked, "licenses": counts, "by_source": {f"{k[0]}|{k[1]}": v for k, v in by_source.items()},
         "attribution_sample": attribution_sample, "license_summary": summary},
    )


def write_artifacts(report: QAReport, artifacts_dir: str | Path, src: Any | None = None) -> dict[str, str]:
    out = Path(artifacts_dir)
    out.mkdir(parents=True, exist_ok=True)
    quality_path = out / "QUALITY_REPORT.json"
    quality_path.write_text(json.dumps(report.quality_report(), indent=2, ensure_ascii=False), encoding="utf-8")

    license_gate = next((g for g in report.gates if g.gate == 4), None)
    audit_path = out / "LICENSE_AUDIT.csv"
    with audit_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        if src is not None:
            # Per-row provenance is mandatory for physical packs: source_url,
            # license, capture licence and attribution travel with every sample.
            writer.writerow(["sample_id", "source_url", "license", "capture_source_license", "attribution"])
            cols = [c for c in ("sample_id", "source_url", "license", "capture_source_license", "attribution") if c in set(src.names())]
            if cols:
                for batch in src.batches(1000, cols):
                    data = batch.to_pydict()
                    n = batch.num_rows
                    for i in range(n):
                        writer.writerow([data.get(c, [""] * n)[i] or "" for c in cols])
        else:
            writer.writerow(["license", "source_host", "items", "attribution_sample"])
            if license_gate:
                for key, items in sorted(license_gate.stats.get("by_source", {}).items()):
                    lic, _, host = key.partition("|")
                    writer.writerow([lic, host, items, license_gate.stats.get("attribution_sample", {}).get(lic, "")])
            else:
                writer.writerow(["", "", 0, ""])
    return {"quality_report": str(quality_path), "license_audit": str(audit_path)}


def _profile_stats(src: _Source, profile: str) -> dict:
    names = set(src.names())
    cols = [c for c in ("split", "is_negative", "ui_state", "meta_json") if c in names]
    splits = {"train": 0, "val": 0, "test": 0}
    negative = 0
    rows = 0
    if cols:
        for batch in src.batches(1000, cols):
            data = batch.to_pydict()
            n = batch.num_rows
            rows += n
            for i in range(n):
                split = str(data.get("split", [""] * n)[i] or "")
                if split in splits:
                    splits[split] += 1
                neg = bool(data.get("is_negative", [False] * n)[i])
                state = str(data.get("ui_state", [""] * n)[i] or "").lower()
                if state in ("error", "disabled", "modal-open"):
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
    evaluator = {
        "digital_gui_v2": ["tools/eval/eval_grounding.py"],
        "physical_vision_v1": ["tools/eval/eval_grounding.py"],
        "document_table_v1": ["tools/eval/eval_document_table.py"],
        "digital_cli_trace_v1": ["tools/eval/eval_cli_traces.py"],
    }.get(profile, ["tools/eval/eval_grounding.py"])
    return {
        "split_distribution": splits if rows else {},
        "hard_negative_ratio": round(negative / rows, 4) if rows else 0.0,
        "evaluator_ready": evaluator,
    }


def run_qa_gate(
    source: Any,
    *,
    slug: str,
    profile: str = "core",
    license_summary: str = "",
    artifacts_dir: str | Path | None = None,
    perceptual_limit: int = 20000,
) -> QAReport:
    profile = resolve_profile(profile)
    src = _Source(source)
    gates = [
        gate_schema(src, profile),
        gate_geometry(src, profile),
        gate_dedupe(src, perceptual_limit=perceptual_limit),
        gate_license(src, profile),
    ]
    report = QAReport(
        slug=slug,
        profile=profile,
        rows=src.num_rows,
        gates=gates,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        license_summary=license_summary or (gates[3].stats.get("license_summary") or ""),
    )
    extra = _profile_stats(src, profile)
    report.split_distribution = extra["split_distribution"]
    report.hard_negative_ratio = extra["hard_negative_ratio"]
    report.evaluator_ready = extra["evaluator_ready"]
    gate5 = GateResult(5, "artifact_generation", True, [], {})
    gates.append(gate5)
    artifacts: dict[str, str] = {}
    if artifacts_dir:
        try:
            artifacts = write_artifacts(report, artifacts_dir, src=src)
        except Exception as exc:
            gate5.ok = False
            gate5.findings = [f"could not write artifacts: {type(exc).__name__}"]
        else:
            gate5.stats = {"files": list(artifacts.values())}
            # Rewrite once with gate 5 included, so the artifact matches the report.
            try:
                write_artifacts(report, artifacts_dir, src=src)
            except Exception:
                pass
    else:
        gate5.stats = {"files": [], "note": "in-memory report only"}
    report.artifacts = artifacts
    return report


def _print_report(report: QAReport) -> None:
    print(f"{report.slug}  profile={report.profile}  rows={report.rows:,}")
    for gate in report.gates:
        mark = "PASS" if gate.ok else "FAIL"
        print(f"  [{mark}] gate {gate.gate} — {gate.name}")
        for finding in gate.findings[:8]:
            print(f"         · {finding}")
    print("\nRESULT:", "PASS" if report.ok else "FAIL")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run the five-gate Datto QA contract on a Parquet file.")
    ap.add_argument("--parquet", required=True)
    ap.add_argument("--slug", default="")
    ap.add_argument("--profile", default="core")
    ap.add_argument("--license-summary", default="")
    ap.add_argument("--out", default="", help="write QUALITY_REPORT.json + LICENSE_AUDIT.csv here")
    ap.add_argument("--perceptual-limit", type=int, default=20000)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    path = Path(args.parquet)
    if not path.exists():
        print(f"error: file not found: {path}", file=sys.stderr)
        return 2
    slug = args.slug or path.stem
    try:
        report = run_qa_gate(
            path,
            slug=slug,
            profile=args.profile,
            license_summary=args.license_summary,
            artifacts_dir=args.out or None,
            perceptual_limit=args.perceptual_limit,
        )
    except Exception as exc:
        print(f"error: could not run QA: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
    else:
        _print_report(report)
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
