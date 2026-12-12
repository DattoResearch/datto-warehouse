"""Tests for Phase 7 buyer eval starters (eval_physical_vision + eval_router)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
EVAL_DIR = REPO / "tools" / "eval"
sys.path.insert(0, str(EVAL_DIR))

import eval_physical_vision as epv  # noqa: E402
import eval_router as er  # noqa: E402
class TestPhase7EvalStarters(unittest.TestCase):
    def test_router_covers_all_live_datasets(self) -> None:
        data = json.loads((REPO / "data" / "datasets.json").read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else data.get("datasets", [])
        slugs = {d.get("slug") or d.get("id") for d in items}
        self.assertEqual(len(slugs), 26)
        missing = sorted(s for s in slugs if er.resolve_route(s) is None)
        self.assertEqual(missing, [], f"Missing router entries: {missing}")

    def test_router_photo_pack_honest_none(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(EVAL_DIR / "eval_router.py"), "--slug", "botanical-agricultural-leaf-vision"],
            capture_output=True,
            text=True,
            check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["region_annotations"], "none")

    def test_physical_vision_self_check_and_eval(self) -> None:
        rows = [
            {
                "sample_id": "025_1",
                "dataset_slug": "025-industrial-panel-gauge-reading",
                "task": "instrument_reading",
                "annotations_json": json.dumps([{"bbox_1000": [100, 100, 400, 400]}]),
                "physical_domain": "industrial_gauge",
                "sensor_reading_value": 42.0,
                "sensor_unit": "psi",
                "tolerance_pct": 5.0,
                "affordance_points_1000": "[]",
            },
            {
                "sample_id": "026_neg",
                "dataset_slug": "026-pcb-hardware-defect-grounding",
                "task": "pcb_defect_grounding",
                "annotations_json": "[]",
                "physical_domain": "pcb",
                "sensor_reading_value": None,
                "sensor_unit": "",
                "tolerance_pct": None,
                "affordance_points_1000": "[]",
            },
            {
                "sample_id": "027_aff",
                "dataset_slug": "027-egocentric-affordance-keyframes",
                "task": "egocentric_affordance",
                "annotations_json": json.dumps([{"bbox_1000": [200, 200, 500, 500]}]),
                "physical_domain": "egocentric",
                "sensor_reading_value": None,
                "sensor_unit": "",
                "tolerance_pct": None,
                "affordance_points_1000": json.dumps([[300, 320]]),
            },
        ]
        preds = [
            {"sample_id": "025_1", "sensor_reading_value": 43.0, "sensor_unit": "PSI", "bbox_1000": [105, 105, 395, 395]},
            {"sample_id": "026_neg", "predictions": []},
            {"sample_id": "027_aff", "affordance_points_1000": [[310, 325]], "bbox_1000": [200, 200, 500, 500]},
        ]
        with tempfile.TemporaryDirectory() as td:
            pq_path = Path(td) / "sample.parquet"
            pred_path = Path(td) / "preds.jsonl"
            pq.write_table(pa.Table.from_pylist(rows), pq_path)
            pred_path.write_text("\n".join(json.dumps(p) for p in preds) + "\n", encoding="utf-8")

            sc = epv.self_check(pq_path)
            self.assertTrue(sc["pass"])
            self.assertEqual(sc["rows"], 3)
            self.assertEqual(sc["hard_negatives"], 1)
            self.assertEqual(sc["rows_with_sensor_reading"], 1)
            self.assertEqual(sc["rows_with_affordance_points"], 1)

            ev = epv.evaluate(pq_path, pred_path)
            self.assertEqual(ev["sensor_reading_accuracy"], 1.0)
            self.assertEqual(ev["sensor_unit_accuracy"], 1.0)
            self.assertEqual(ev["affordance_point_hit_rate"], 1.0)
            self.assertEqual(ev["bbox_iou50_rate"], 1.0)
            self.assertEqual(ev["hard_negative_rejection_rate"], 1.0)

            # Verify router CLI invokes eval_physical_vision cleanly
            proc = subprocess.run(
                [sys.executable, str(EVAL_DIR / "eval_router.py"), "--slug", "025-industrial-panel-gauge-reading", "--self-check", str(pq_path), "--json"],
                capture_output=True,
                text=True,
                check=True,
            )
            routed = json.loads(proc.stdout)
            self.assertTrue(routed["pass"])
if __name__ == "__main__":
    unittest.main()
