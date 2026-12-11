"""Tests for tools/factory_v2: schema contract, 5-gate QA, zero-disk packer.

Run with the factory venv (pyarrow + Pillow):
    /path/to/datto-factory/.venv/bin/python -m unittest tests.test_factory_v2 -v
"""

from __future__ import annotations

import hashlib
import io
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    from PIL import Image

    HAVE_DEPS = True
except Exception:  # pragma: no cover
    HAVE_DEPS = False

from factory_v2.qa_gate import run_qa_gate  # noqa: E402
from factory_v2.schema_contract import (  # noqa: E402
    CORE_COLUMNS,
    PROFILES,
    arrow_schema,
    validate_dataframe_against_profile,
)
from factory_v2.stream_packer import hash_file, pack  # noqa: E402


def make_image(seed: int, size: int = 64) -> bytes:
    rng = random.Random(seed)
    raw = bytes(rng.randrange(256) for _ in range(size * size * 3))
    im = Image.frombytes("RGB", (size, size), raw)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def image_bytes(seed: int) -> bytes:
    buf = io.BytesIO()
    Image.open(io.BytesIO(make_image(seed))).save(buf, format="WEBP", quality=90)
    return buf.getvalue()


def row_for(i: int, profile: str = "core", *, split: str | None = None, license_value: str = "CC-BY-4.0", bbox=None, image: bytes | None = None) -> dict:
    webp = image if image is not None else image_bytes(1000 + i)
    row = {
        "sample_id": f"s{i:04d}",
        "dataset_slug": "test-pack",
        "source_url": f"https://example.com/page/{i}",
        "license": license_value,
        "attribution": "Example Author",
        "kind": "ui",
        "image_webp": webp,
        "width": 64,
        "height": 64,
        "image_sha256": hashlib.sha256(webp).hexdigest(),
        "annotation_count": 1,
        "annotations_json": json.dumps(
            [{"bbox_1000": bbox or [10, 10, 300, 200], "point_1000": [50, 50], "instruction": "click"}]
        ),
        "caption": f"screen {i}",
        "task": "Click the element",
        "meta_json": "{}",
        "split": split or ("train", "val", "test")[i % 3],
        "vlm_messages_json": "[]",
    }
    if profile != "core":
        for name, kind, _desc in PROFILES[profile]:
            if name == "bbox_px":
                row[name] = "[14,9,432,288]"
            elif name == "affordance_points_1000":
                row[name] = "[[12,34],[56,78]]"
            elif kind == "bool":
                row[name] = False
            elif kind == "int32":
                row[name] = 1440
            elif kind == "float":
                row[name] = 1.5
            elif name == "capture_source_license":
                row[name] = "CC-BY-4.0"
            elif name == "physical_domain":
                row[name] = "industrial"
            elif name == "sensor_unit":
                row[name] = "bar"
            else:
                row[name] = "button" if name == "element_role" else "default"
    return row


def make_table(rows: list[dict], profile: str = "core"):
    return pa.Table.from_pylist(rows, schema=arrow_schema(profile))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not HAVE_DEPS:
            raise unittest.SkipTest("pyarrow / Pillow not installed — run with the factory venv")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class TestSchemaContract(Base):
    def test_core_has_17_columns(self):
        self.assertEqual(len(CORE_COLUMNS), 17)
        self.assertEqual([n for n, _t, _d in CORE_COLUMNS][0], "sample_id")

    def test_profile_is_additive(self):
        table = make_table([row_for(0, "digital_gui_v2")], "digital_gui_v2")
        report = validate_dataframe_against_profile(table, "digital_gui_v2")
        self.assertTrue(report.ok, report.findings)
        self.assertEqual(len(report.columns), 17 + 7)

    def test_missing_profile_column_fails(self):
        table = make_table([row_for(0, "digital_gui_v2")], "digital_gui_v2").drop(["viewport_w"])
        report = validate_dataframe_against_profile(table, "digital_gui_v2")
        self.assertFalse(report.ok)
        self.assertTrue(any("viewport_w" in f for f in report.findings))

    def test_missing_core_column_fails(self):
        table = make_table([row_for(0)])[:0]
        table = table.drop(["annotations_json"])
        report = validate_dataframe_against_profile(table, "core")
        self.assertFalse(report.ok)


class TestQAGate(Base):
    def test_digital_gui_profile_passes(self):
        table = make_table([row_for(i, "digital_gui_v2") for i in range(12)], "digital_gui_v2")
        report = run_qa_gate(table, slug="digital-pack", profile="digital_gui_v2")
        self.assertTrue(report.ok, [g.findings for g in report.gates])

    def test_physical_profile_passes(self):
        table = make_table([row_for(i, "physical_vision_v1") for i in range(9)], "physical_vision_v1")
        report = run_qa_gate(table, slug="physical-pack", profile="physical_vision_v1")
        self.assertTrue(report.ok, [g.findings for g in report.gates])

    def test_bbox_out_of_bounds_fails_gate_2(self):
        rows = [row_for(i) for i in range(6)]
        rows[2]["annotations_json"] = json.dumps([{"bbox_1000": [2000, 10, 30, 40]}])
        report = run_qa_gate(make_table(rows), slug="bad-box")
        self.assertFalse(report.ok)
        self.assertFalse(report.gates[1].ok)
        self.assertTrue(any("bbox_1000" in f for f in report.gates[1].findings))

    def test_degenerate_bbox_fails(self):
        rows = [row_for(i) for i in range(3)]
        rows[0]["annotations_json"] = json.dumps([{"bbox_1000": [500, 500, 100, 600]}])
        report = run_qa_gate(make_table(rows), slug="degenerate")
        self.assertFalse(report.gates[1].ok)

    def test_exact_duplicate_across_splits_fails_gate_3(self):
        image = image_bytes(7)
        rows = [row_for(i, split="train", image=image) for i in range(3)]
        rows += [row_for(10 + i, split="test", image=image) for i in range(2)]
        report = run_qa_gate(make_table(rows), slug="leaky")
        self.assertFalse(report.gates[2].ok)
        self.assertTrue(any("identical image" in f for f in report.gates[2].findings))

    def test_near_duplicate_across_splits_fails(self):
        base = make_image(42, 64)
        im = Image.open(io.BytesIO(base)).convert("RGB")
        pixels = im.load()
        pixels[0, 0] = (255, 255, 255)
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        near = buf.getvalue()
        from factory_v2.stream_packer import encode_webp

        webp_a, _, _ = encode_webp(base)
        webp_b, _, _ = encode_webp(near)
        rows = [row_for(0, split="train", image=webp_a), row_for(1, split="test", image=webp_b)]
        for row in rows:
            row["kind"] = "image"  # perceptual leakage applies to photographic packs
        report = run_qa_gate(make_table(rows), slug="near-leak")
        self.assertFalse(report.gates[2].ok)

    def test_cc_by_nc_license_fails_gate_4(self):
        rows = [row_for(i) for i in range(4)]
        rows[1]["license"] = "CC-BY-NC-4.0"
        report = run_qa_gate(make_table(rows), slug="nc")
        self.assertFalse(report.gates[3].ok)
        self.assertTrue(any("restricted" in f or "allowlist" in f for f in report.gates[3].findings))

    def test_unknown_and_empty_license_fail(self):
        rows = [row_for(i) for i in range(4)]
        rows[0]["license"] = "Unknown"
        rows[1]["license"] = ""
        report = run_qa_gate(make_table(rows), slug="unknown")
        self.assertFalse(report.gates[3].ok)

    def test_artifacts_are_written(self):
        table = make_table([row_for(i) for i in range(6)])
        out = self.dir / "qa"
        report = run_qa_gate(table, slug="artifacts", artifacts_dir=out)
        self.assertTrue(report.ok, [g.findings for g in report.gates])
        self.assertTrue((out / "QUALITY_REPORT.json").exists())
        self.assertTrue((out / "LICENSE_AUDIT.csv").exists())
        payload = json.loads((out / "QUALITY_REPORT.json").read_text())
        self.assertTrue(payload["pass"])
        self.assertIn("CC-BY-4.0", (out / "LICENSE_AUDIT.csv").read_text())


class TestStreamPacker(Base):
    def _jsonl(self, n: int = 10, profile: str = "digital_gui_v2") -> Path:
        img_dir = self.dir / "img"
        img_dir.mkdir(exist_ok=True)
        path = self.dir / "records.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for i in range(n):
                (img_dir / f"{i}.png").write_bytes(make_image(2000 + i))
                rec = {
                    "sample_id": f"s{i:03d}",
                    "source_url": f"https://example.com/page/{i}",
                    "license": "CC-BY-4.0",
                    "attribution": "Example",
                    "kind": "ui",
                    "image_file": f"img/{i}.png",
                    "caption": f"screen {i}",
                    "task": "Find the button",
                    "annotations": [{"bbox_1000": [10, 10, 300, 200], "point_1000": [50, 50], "instruction": "click"}],
                    "viewport_w": 1440,
                    "viewport_h": 900,
                    "bbox_px": "[14,9,432,288]",
                    "element_role": "button",
                    "is_negative": False,
                    "ui_state": "default",
                    "recovery_action": "",
                }
                fh.write(json.dumps(rec) + "\n")
        return path

    def test_dry_run_builds_qa_without_upload(self):
        out = self.dir / "out"
        kept = self.dir / "kept.parquet"
        result = pack(
            self._jsonl(12),
            slug="dry-pack",
            profile="digital_gui_v2",
            out_dir=out,
            upload=False,
            keep_parquet=kept,
            min_rows=5,
        )
        self.assertTrue(result["dry_run"])
        self.assertFalse(result["uploaded"])
        self.assertEqual(result["rows"], 12)
        self.assertEqual(result["annotations"], 12)
        self.assertTrue(result["qa"]["pass"], result["qa"])
        self.assertTrue(kept.exists())
        self.assertEqual(hash_file(kept)[0], result["sha256"])
        self.assertTrue((out / "qa" / "QUALITY_REPORT.json").exists())
        self.assertEqual(result["manifest"]["rows"], 12)
        self.assertEqual(result["manifest"]["profile"], "digital_gui_v2")

    def test_min_rows_refuses(self):
        with self.assertRaises(RuntimeError):
            pack(self._jsonl(3), slug="tiny", out_dir=self.dir / "out", min_rows=99)

    def test_parquet_input_runs_qa_only(self):
        rows = [row_for(i) for i in range(6)]
        src = self.dir / "src.parquet"
        pq.write_table(make_table(rows), src, compression="zstd")
        result = pack(src, slug="recheck", out_dir=self.dir / "out")
        self.assertEqual(result["rows"], 6)
        self.assertTrue(result["qa"]["pass"])

    def test_broken_license_blocks_pack(self):
        path = self._jsonl(6)
        lines = path.read_text().splitlines()
        rec = json.loads(lines[0])
        rec["license"] = "CC-BY-NC-4.0"
        lines[0] = json.dumps(rec)
        path.write_text("\n".join(lines) + "\n")
        result = pack(path, slug="blocked", out_dir=self.dir / "out", min_rows=1)
        self.assertFalse(result["qa"]["pass"])
        self.assertEqual(result.get("error"), "qa_gate_failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
