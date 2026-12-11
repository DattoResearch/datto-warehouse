from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "eval"))
sys.path.insert(0, str(REPO / "tools" / "qa_enterprise"))
sys.path.insert(0, str(REPO / "tools"))

import cross_pack_dedupe  # noqa: E402
import eval_cli_traces  # noqa: E402
import eval_document_table  # noqa: E402
import eval_grounding  # noqa: E402
import hard_negative_auditor  # noqa: E402
import log_erratum  # noqa: E402
import sync_catalog_telemetry  # noqa: E402


def write_parquet(path: Path, rows: list[dict], columns: dict[str, pa.DataType]):
    arrays = {name: [r.get(name) for r in rows] for name in columns}
    pq.write_table(pa.table(arrays, schema=pa.schema([(k, v) for k, v in columns.items()])), path)


class GroundingEvalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_self_check_and_predictions(self):
        gt = self.root / "gt.parquet"
        write_parquet(
            gt,
            [
                {"sample_id": "a", "split": "train", "annotations_json": json.dumps([{"label": "x", "bbox_1000": [100, 100, 300, 300], "point_1000": [200, 200]}])},
                {"sample_id": "b", "split": "val", "annotations_json": json.dumps([{"label": "y", "bbox_1000": [500, 500, 700, 700], "point_1000": [600, 600]}])},
            ],
            {"sample_id": pa.string(), "split": pa.string(), "annotations_json": pa.string()},
        )
        check = eval_grounding.self_check(gt)
        self.assertEqual(check["status"], "PASS")
        self.assertEqual(check["annotations"], 2)
        preds = self.root / "preds.jsonl"
        preds.write_text(
            "\n".join(
                [
                    json.dumps({"sample_id": "a", "bbox_1000": [100, 100, 300, 300], "point_1000": [200, 200]}),
                    json.dumps({"sample_id": "b", "bbox_1000": [500, 500, 700, 700], "point_1000": [600, 600]}),
                ]
            ),
            encoding="utf-8",
        )
        result = eval_grounding.evaluate(gt, preds)
        self.assertEqual(result["iou_at_0_5"], 1.0)
        self.assertEqual(result["iou_at_0_75"], 1.0)
        self.assertEqual(result["point_in_bbox_accuracy"], 1.0)

    def test_bad_point_fails(self):
        gt = self.root / "bad.parquet"
        write_parquet(
            gt,
            [{"sample_id": "a", "split": "train", "annotations_json": json.dumps([{"bbox_1000": [100, 100, 300, 300], "point_1000": [1200, 200]}])}],
            {"sample_id": pa.string(), "split": pa.string(), "annotations_json": pa.string()},
        )
        self.assertEqual(eval_grounding.self_check(gt)["status"], "FAIL")


class DocumentTableEvalTest(unittest.TestCase):
    def test_self_check_and_exact_match(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gt = root / "gt.parquet"
            cells = [{"r": 0, "c": 0, "text": "A", "bbox_1000": [10, 10, 100, 100]}, {"r": 0, "c": 1, "text": "B", "bbox_1000": [100, 10, 200, 100]}]
            write_parquet(
                gt,
                [{"sample_id": "a", "table_cells_json": json.dumps(cells), "row_count": 1, "col_count": 2}],
                {"sample_id": pa.string(), "table_cells_json": pa.string(), "row_count": pa.int32(), "col_count": pa.int32()},
            )
            self.assertEqual(eval_document_table.self_check(gt)["status"], "PASS")
            preds = root / "p.jsonl"
            preds.write_text(json.dumps({"sample_id": "a", "cells": cells}) + "\n", encoding="utf-8")
            result = eval_document_table.evaluate(gt, preds)
            self.assertEqual(result["exact_cell_match"], 1.0)
            self.assertEqual(result["exact_table_match"], 1.0)


class CliTraceEvalTest(unittest.TestCase):
    def test_valid_trace_and_dangerous_command(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            good = root / "good.parquet"
            write_parquet(
                good,
                [{"sample_id": "a", "split": "train", "error_stderr": "boom", "fix_command": "make", "exit_code_before": 2, "exit_code_after": 0}],
                {"sample_id": pa.string(), "split": pa.string(), "error_stderr": pa.string(), "fix_command": pa.string(), "exit_code_before": pa.int32(), "exit_code_after": pa.int32()},
            )
            self.assertEqual(eval_cli_traces.self_check(good)["status"], "PASS")
            bad = root / "bad.parquet"
            write_parquet(
                bad,
                [{"sample_id": "b", "split": "train", "error_stderr": "x", "fix_command": "rm -rf /", "exit_code_before": 1, "exit_code_after": 0}],
                {"sample_id": pa.string(), "split": pa.string(), "error_stderr": pa.string(), "fix_command": pa.string(), "exit_code_before": pa.int32(), "exit_code_after": pa.int32()},
            )
            result = eval_cli_traces.self_check(bad)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(len(result["dangerous_commands"]), 1)


class CrossPackTest(unittest.TestCase):
    def _root(self, overlap: bool) -> Path:
        td = tempfile.mkdtemp()
        root = Path(td)
        (root / "data" / "preview_rows").mkdir(parents=True)
        index = [{"slug": "a", "sha256": "a" * 64}, {"slug": "b", "sha256": "b" * 64}]
        (root / "data" / "companions_index.json").write_text(json.dumps(index), encoding="utf-8")
        thumb = "SAME"
        for slug, split in (("a", "train"), ("b", "test" if overlap else "test")):
            (root / "data" / "preview_rows" / f"{slug}.json").write_text(
                json.dumps({"rows": [{"sample_id": "same" if overlap else slug, "split": split, "source_url": "https://x/same" if overlap else f"https://x/{slug}", "image": {"thumb_webp_b64": thumb if overlap else slug}}]}),
                encoding="utf-8",
            )
        return root

    def test_overlap_fails(self):
        result = cross_pack_dedupe.audit(self._root(True))
        self.assertEqual(result["status"], "FAIL")
        self.assertGreaterEqual(result["counts"]["duplicate_sample_ids"], 1)

    def test_clean_passes(self):
        result = cross_pack_dedupe.audit(self._root(False))
        self.assertEqual(result["status"], "PASS")


class HardNegativeTest(unittest.TestCase):
    def test_ratio(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data" / "companions").mkdir(parents=True)
            (root / "data" / "companions" / "a.manifest.json").write_text(json.dumps({"profile": "physical_vision_v1"}), encoding="utf-8")
            parquet = root / "a.parquet"
            write_parquet(
                parquet,
                [{"sample_id": "x", "split": "train", "is_negative": True}] * 2 + [{"sample_id": "y", "split": "train", "is_negative": False}] * 8,
                {"sample_id": pa.string(), "split": pa.string(), "is_negative": pa.bool_()},
            )
            result = hard_negative_auditor.audit_pack("a", "physical_vision_v1", "Physical AI", root)
            self.assertEqual(result["negative_rows"], 2)
            self.assertEqual(result["ratio"], 0.2)
            self.assertEqual(result["status"], "PASS")


class ErratumTest(unittest.TestCase):
    def test_log_and_update(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rc = log_erratum.main(["--root", str(root), "--slug", "a", "--status", "OPEN", "--summary", "bad row"])
            self.assertEqual(rc, 0)
            data = json.loads((root / "data" / "erratum.json").read_text())
            self.assertEqual(len(data["entries"]), 1)
            eid = data["entries"][0]["id"]
            rc = log_erratum.main(["--root", str(root), "--id", eid, "--slug", "a", "--status", "PATCHED", "--revision", "2026-W51", "--sha256", "a" * 64, "--summary", "bad row"])
            self.assertEqual(rc, 0)
            data = json.loads((root / "data" / "erratum.json").read_text())
            self.assertEqual(data["entries"][0]["status"], "PATCHED")
            self.assertIn("Erratum", (root / "ERRATUM_LOG.md").read_text())


class TelemetryTest(unittest.TestCase):
    def test_build_and_cross_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "data").mkdir()
            (root / "functions" / "_lib").mkdir(parents=True)
            datasets = {
                "datasets": [
                    {"slug": "a", "title": "A", "price_usd": 10, "rows_count": 100, "annotated_count": 50, "vertical": "digital-agents", "status": "live"},
                    {"slug": "b", "title": "B", "price_usd": 20, "rows_count": 200, "annotated_count": 100, "vertical": "physical-ai", "status": "live"},
                ],
                "bundles": [
                    {"slug": "all-access-pass", "title": "All", "price_usd": 25, "included_slugs": ["a", "b"], "status": "live"},
                ],
            }
            (root / "data/datasets.json").write_text(json.dumps(datasets), encoding="utf-8")
            (root / "data/companions_index.json").write_text(
                json.dumps([
                    {"slug": "a", "rows": 100, "annotations": 50, "bytes": 1000, "revision": "2026-W50"},
                    {"slug": "b", "rows": 200, "annotations": 100, "bytes": 2000, "revision": "2026-W50"},
                ]),
                encoding="utf-8",
            )
            (root / "data/CROSS_PACK_AUDIT.json").write_text(json.dumps({"status": "PASS", "packs_audited": 2, "counts": {}}), encoding="utf-8")
            (root / "data/erratum.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
            (root / "CHANGELOG.md").write_text("2026-W50\n", encoding="utf-8")
            catalog = 'export const DATASETS = Object.freeze({\n  "a": { priceUsd: 10 },\n  "b": { priceUsd: 20 },\n  "all-access-pass": { priceUsd: 25 },\n});\nexport const BUNDLES = Object.freeze({\n});\n'
            (root / "functions/_lib/catalog.js").write_text(catalog, encoding="utf-8")
            report = sync_catalog_telemetry.build(root)
            self.assertEqual(report["validation"]["status"], "PASS")
            self.assertEqual(report["total_rows"], 300)
            self.assertEqual(report["total_annotations"], 150)
            self.assertEqual(report["latest_revision"], "2026-W50")
            self.assertEqual(report["breakdown_by_vertical"]["physical-ai"]["packs"], 1)
            # Missing companion row must fail the cross-validation.
            (root / "data/companions_index.json").write_text(json.dumps([{"slug": "a", "rows": 100, "annotations": 50}]), encoding="utf-8")
            self.assertEqual(sync_catalog_telemetry.build(root)["validation"]["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
