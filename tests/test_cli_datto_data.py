"""End-to-end tests for the `datto` CLI against a local mock of datto-warehouse.

Run (factory venv has pyarrow):
    .venv/bin/python -m unittest discover -s tests -p "test_cli_datto_data.py" -v

No network, no production, no real grant: the mock server serves the same JSON
shapes the live site serves (`/data/datasets.json`, `/data/companions_index.json`,
`/data/companions/<slug>.manifest.json`, `POST /api/download`).
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "cli" / "datto-data"))

try:
    import pyarrow as pa
    import pyarrow.parquet as pq

    HAVE_PYARROW = True
except Exception:  # pragma: no cover
    HAVE_PYARROW = False

from datto_data import cli  # noqa: E402
from datto_data.client import DattoClient  # noqa: E402

SLUG = "web-ui-grounding-core"
SLUG2 = "chart-plot-visual-qa-core"
SLUG3 = "botanical-agricultural-leaf-vision"
GOOD_GRANT = "g" * 64
REVISION = "2026-W50"
COLUMNS = [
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


def make_rows(
    n: int = 5,
    bad_bbox: bool = False,
    drop: str | None = None,
    splits: tuple[str, ...] = ("train",),
    unique_sha: bool = True,
) -> dict:
    rows = {c: [] for c in COLUMNS}
    for i in range(n):
        bbox = [2000, 10, 30, 40] if bad_bbox else [10 + i, 20, 100 + i, 200]
        ann = [
            {
                "label": f"Button {i}",
                "category": "button",
                "bbox_1000": bbox,
                "point_1000": [50, 60],
                "element_modality": "text",
                "instruction": "Click it",
            }
        ]
        for c in COLUMNS:
            if c == "sample_id":
                rows[c].append(f"s{i:04d}")
            elif c == "dataset_slug":
                rows[c].append(SLUG)
            elif c == "image_webp":
                rows[c].append(b"\x00\x01\x02" + bytes([i]))
            elif c in ("width", "height"):
                rows[c].append(1024)
            elif c == "annotation_count":
                rows[c].append(1)
            elif c == "annotations_json":
                rows[c].append(json.dumps(ann))
            elif c == "split":
                rows[c].append(splits[i % len(splits)])
            elif c == "task":
                rows[c].append("Click the element")
            elif c == "meta_json":
                rows[c].append("{}")
            elif c == "vlm_messages_json":
                rows[c].append("[]")
            elif c == "image_sha256":
                rows[c].append(hashlib.sha256(str(i).encode()).hexdigest() if unique_sha else "a" * 64)
            else:
                rows[c].append(f"{c}-{i}")
    if drop:
        rows.pop(drop, None)
    return rows


def to_parquet(rows: dict) -> bytes:
    arrays = {}
    for key, values in rows.items():
        if key in ("width", "height", "annotation_count"):
            arrays[key] = pa.array(values, type=pa.int32())
        else:
            arrays[key] = pa.array(values)
    table = pa.table(arrays)
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="snappy")
    return buf.getvalue()


class MockDatto(BaseHTTPRequestHandler):
    parquet_bytes = b""
    tampered = b""
    manifest: dict = {}
    index: list = []
    catalog: dict = {}
    logged: list = []

    def log_message(self, format, *args):  # noqa: A002 - silence server logging
        pass

    def _send(self, status: int, body: bytes, ctype: str = "application/json"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/data/datasets.json":
            self._send(200, json.dumps(self.catalog).encode())
        elif self.path == "/data/companions_index.json":
            self._send(200, json.dumps(self.index).encode())
        elif self.path == f"/data/companions/{SLUG}.manifest.json":
            self._send(200, json.dumps(self.manifest).encode())
        elif self.path == f"/data/companions/{SLUG}.checksums.json":
            self._send(
                200,
                json.dumps(
                    {"files": [{"sha256": self.manifest["sha256"], "bytes": len(self.parquet_bytes)}]}
                ).encode(),
            )
        elif self.path.endswith(".README_SCHEMA.md"):
            self._send(200, b"# schema card\n", "text/markdown")
        elif self.path.endswith(".load_sample.py"):
            self._send(200, b"print('hi')\n", "text/x-python")
        else:
            self._send(404, json.dumps({"error": "unknown_slug"}).encode())

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        MockDatto.logged.append(body)
        if self.path != "/api/download":
            self._send(404, json.dumps({"error": "not_found"}).encode())
            return
        grant = body.get("grant_id")
        if grant == "tampered":
            self._send(200, self.tampered, "application/octet-stream")
        elif grant == GOOD_GRANT:
            self._send(200, self.parquet_bytes, "application/octet-stream")
        else:
            self._send(403, json.dumps({"error": "grant_does_not_cover_slug"}).encode())


def start_server() -> tuple[ThreadingHTTPServer, str]:
    srv = ThreadingHTTPServer(("127.0.0.1", 0), MockDatto)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not HAVE_PYARROW:
            raise unittest.SkipTest("pyarrow not installed — run with the factory venv")
        cls.parquet = to_parquet(make_rows())
        cls.srv, cls.base = start_server()
        MockDatto.parquet_bytes = cls.parquet
        flipped = bytearray(cls.parquet)
        flipped[100] ^= 0x01  # flip exactly one bit
        MockDatto.tampered = bytes(flipped)
        MockDatto.manifest = {
            "slug": SLUG,
            "title": "Web UI Grounding Core",
            "revision": REVISION,
            "rows": 5,
            "annotations": 5,
            "bytes": len(cls.parquet),
            "sha256": hashlib.sha256(cls.parquet).hexdigest(),
            "task_type": "gui_grounding",
            "coordinate_system": "0-1000 normalized, origin top-left",
            "region_annotations": "bbox_1000 + point_1000",
            "license_summary": "MIT",
            "splits": {"train": 5},
            "sample": {"hf_repo": "https://huggingface.co/datasets/DattoResearch/web-ui-grounding-core-sample"},
            "columns": [{"name": c} for c in COLUMNS],
        }
        MockDatto.index = [
            {"slug": SLUG, "title": "Web UI Grounding Core", "rows": 5, "annotations": 5, "price_usd": 79, "revision": REVISION, "task_type": "gui_grounding"},
            {"slug": SLUG2, "title": "Chart QA", "rows": 10, "annotations": 40, "price_usd": 59, "revision": REVISION, "task_type": "chart_qa"},
            {"slug": SLUG3, "title": "Botanical Leaf Vision", "rows": 7, "annotations": 0, "price_usd": 49, "revision": REVISION, "task_type": "image_classification + vlm_captioning"},
        ]
        MockDatto.catalog = {
            "datasets": [
                {"slug": SLUG, "title": "Web UI Grounding Core (Desktop & Mobile)", "pillar": "UI Grounding", "price_usd": 79, "rows_count": 5, "annotated_count": 5, "vertical": "digital-agents"},
                {"slug": SLUG2, "title": "Chart Plot QA", "pillar": "Computer Vision", "price_usd": 59, "rows_count": 10, "annotated_count": 40, "vertical": "document-ai"},
                {"slug": SLUG3, "title": "Botanical & Agricultural Leaf Vision", "pillar": "Computer Vision", "price_usd": 49, "rows_count": 7, "annotated_count": 0, "vertical": "physical-ai"},
            ],
            "bundles": [
                {"slug": "all-access-pass", "title": "All-Access Vault", "price_usd": 199, "included_slugs": [SLUG, SLUG2, SLUG3], "status": "live"},
                {"slug": "bundle-digital-agents", "title": "Digital Agents & Code CLI Bundle", "price_usd": 50, "included_slugs": [SLUG], "status": "live"},
            ],
        }
        os.environ["DATTO_BASE_URL"] = cls.base

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        os.environ.pop("DATTO_BASE_URL", None)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        MockDatto.logged.clear()

    def tearDown(self):
        self.tmp.cleanup()


class TestListInfo(Base):
    def test_list_json(self):
        code, out, _ = run_cli("list", "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual([d["slug"] for d in data], sorted([SLUG, SLUG2, SLUG3]))
        by_slug = {d["slug"]: d for d in data}
        self.assertEqual(by_slug[SLUG]["revision"], REVISION)
        self.assertTrue(by_slug[SLUG]["title"].endswith("(Desktop & Mobile)"))
        self.assertEqual(by_slug[SLUG]["domain"], "digital")

    def test_list_table(self):
        code, out, _ = run_cli("list")
        self.assertEqual(code, 0)
        self.assertIn(SLUG, out)
        self.assertIn("REVISION", out)
        self.assertIn("TASK_TYPE", out)
        self.assertIn(REVISION, out)

    def test_list_task_filter(self):
        code, out, _ = run_cli("list", "--json", "--task", "chart")
        self.assertEqual(code, 0)
        self.assertEqual([d["slug"] for d in json.loads(out)], [SLUG2])

    def test_list_domain_filter(self):
        code, out, _ = run_cli("list", "--json", "--domain", "physical")
        self.assertEqual(code, 0)
        self.assertEqual([d["slug"] for d in json.loads(out)], [SLUG3])
        code, out, _ = run_cli("list", "--json", "--domain", "digital")
        self.assertEqual(code, 0)
        self.assertEqual([d["slug"] for d in json.loads(out)], sorted([SLUG, SLUG2]))

    def test_list_vertical_filter(self):
        code, out, _ = run_cli("list", "--json", "--vertical", "digital-agents")
        self.assertEqual(code, 0)
        self.assertEqual([d["slug"] for d in json.loads(out)], [SLUG])
        code, out, _ = run_cli("list", "--json", "--vertical", "physical-ai")
        self.assertEqual(code, 0)
        self.assertEqual([d["slug"] for d in json.loads(out)], [SLUG3])

    def test_bundles_command(self):
        code, out, _ = run_cli("bundles", "--json")
        self.assertEqual(code, 0)
        rows = json.loads(out)
        self.assertEqual([r["slug"] for r in rows], ["all-access-pass", "bundle-digital-agents"])
        self.assertEqual(rows[1]["pack_count"], 1)
        self.assertEqual(rows[1]["savings_usd"], 29.0)

    def test_info_known(self):
        code, out, _ = run_cli("info", SLUG)
        self.assertEqual(code, 0)
        self.assertIn(REVISION, out)
        self.assertIn(MockDatto.manifest["sha256"], out)
        self.assertIn("0-1000", out)

    def test_info_json(self):
        code, out, _ = run_cli("info", SLUG, "--json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["slug"], SLUG)
        self.assertEqual(payload["sha256"], MockDatto.manifest["sha256"])

    def test_info_unknown_suggests(self):
        code, out, err = run_cli("info", "web-ui-grounding")
        self.assertEqual(code, 2)
        self.assertIn("Did you mean", err)
        self.assertIn(SLUG, err)
        self.assertNotIn("Traceback", err)


class TestPull(Base):
    def test_pull_success_verifies(self):
        code, out, err = run_cli("pull", SLUG, "--grant", GOOD_GRANT, "--out", str(self.dir))
        self.assertEqual(code, 0, err)
        target = self.dir / f"{SLUG}.parquet"
        self.assertTrue(target.exists())
        self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(), MockDatto.manifest["sha256"])
        self.assertIn("VERIFIED", out)
        self.assertIn("MB (100%)", out)
        self.assertEqual(list(self.dir.glob("*.part")), [], "partial file must not survive")
        self.assertEqual(MockDatto.logged[-1]["dataset_slug"], SLUG)

    def test_pull_bundle(self):
        code, out, err = run_cli("pull", "--bundle", "bundle-digital-agents", "--grant", GOOD_GRANT, "--out", str(self.dir))
        self.assertEqual(code, 0, err)
        self.assertTrue((self.dir / f"{SLUG}.parquet").exists())

    def test_pull_detects_tampering(self):
        code, out, err = run_cli("pull", SLUG, "--grant", "tampered", "--out", str(self.dir))
        self.assertEqual(code, 1)
        self.assertIn("INTEGRITY ERROR", err)
        self.assertIn("expected:", err)
        self.assertIn("actual", err)
        self.assertFalse((self.dir / f"{SLUG}.parquet").exists())
        self.assertFalse((self.dir / f"{SLUG}.parquet.part").exists())
        self.assertEqual(list(self.dir.glob("*.part")), [])

    def test_pull_bad_grant_is_clean(self):
        code, _, err = run_cli("pull", SLUG, "--grant", "nope", "--out", str(self.dir))
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)
        self.assertIn("grant", err.lower())

    def test_pull_missing_grant_is_clean(self):
        os.environ.pop("DATTO_GRANT_ID", None)
        code, _, err = run_cli("pull", SLUG, "--out", str(self.dir))
        self.assertEqual(code, 2)
        self.assertIn("grant", err.lower())
        self.assertNotIn("Traceback", err)

    def test_pull_grant_from_env(self):
        os.environ["DATTO_GRANT_ID"] = GOOD_GRANT
        try:
            code, _, err = run_cli("pull", SLUG, "--out", str(self.dir))
        finally:
            os.environ.pop("DATTO_GRANT_ID", None)
        self.assertEqual(code, 0, err)

    def test_pull_with_companions(self):
        code, _, err = run_cli("pull", SLUG, "--grant", GOOD_GRANT, "--out", str(self.dir), "--with-companions")
        self.assertEqual(code, 0, err)
        self.assertTrue((self.dir / f"{SLUG}.README_SCHEMA.md").exists())
        self.assertTrue((self.dir / f"{SLUG}.load_sample.py").exists())

    def test_pull_skip_verify_still_writes(self):
        code, out, err = run_cli("pull", SLUG, "--grant", "tampered", "--out", str(self.dir), "--skip-verify")
        self.assertEqual(code, 0, err)
        self.assertIn("UNVERIFIED", out)


class TestValidate(Base):
    def _write(self, rows: dict, name: str = "pack.parquet") -> Path:
        p = self.dir / name
        p.write_bytes(to_parquet(rows))
        return p

    def test_validate_pass(self):
        p = self._write(make_rows())
        code, out, _ = run_cli("validate", str(p), "--manifest", self._manifest_file())
        self.assertEqual(code, 0)
        self.assertIn("RESULT: PASS", out)
        self.assertNotIn("[FAIL]", out)

    def test_validate_missing_column(self):
        p = self._write(make_rows(drop="vlm_messages_json"))
        code, out, _ = run_cli("validate", str(p), "--manifest", self._manifest_file())
        self.assertEqual(code, 1)
        self.assertIn("required_columns", out)
        self.assertIn("[FAIL]", out)

    def test_validate_bbox_out_of_range(self):
        p = self._write(make_rows(bad_bbox=True))
        code, out, _ = run_cli("validate", str(p), "--manifest", self._manifest_file())
        self.assertEqual(code, 1)
        self.assertIn("bbox_1000_range", out)

    def test_validate_degenerate_bbox(self):
        rows = make_rows()
        rows["annotations_json"][0] = json.dumps([{"bbox_1000": [500, 500, 100, 600]}])
        p = self._write(rows)
        code, out, _ = run_cli("validate", str(p), "--manifest", self._manifest_file())
        self.assertEqual(code, 1)
        self.assertIn("inverted", out)

    def test_validate_json_mode(self):
        p = self._write(make_rows())
        code, out, _ = run_cli("validate", str(p), "--manifest", self._manifest_file(), "--json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["rows"], 5)

    def test_validate_strict_duplicate_id(self):
        rows = make_rows()
        rows["sample_id"][1] = rows["sample_id"][0]
        p = self._write(rows)
        code, out, _ = run_cli("validate", str(p), "--manifest", self._manifest_file(), "--strict")
        self.assertEqual(code, 1)
        self.assertIn("unique_sample_id", out)

    def test_validate_strict_pass(self):
        p = self._write(make_rows(n=120, splits=("train", "val", "test")))
        code, out, _ = run_cli("validate", str(p), "--manifest", self._manifest_file(), "--strict")
        self.assertEqual(code, 0, out)
        self.assertIn("split_coverage", out)

    def _manifest_file(self) -> str:
        path = self.dir / "manifest.json"
        path.write_text(json.dumps(MockDatto.manifest))
        return str(path)


class TestVerifyHash(Base):
    def test_verify_hash_expected(self):
        p = self.dir / "pack.parquet"
        p.write_bytes(to_parquet(make_rows()))
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        code, out, _ = run_cli("verify-hash", str(p), "--expected", digest)
        self.assertEqual(code, 0)
        self.assertIn("MATCH", out)

    def test_verify_hash_mismatch(self):
        p = self.dir / "pack.parquet"
        p.write_bytes(b"not the real bytes")
        code, out, _ = run_cli("verify-hash", str(p), "--expected", "0" * 64)
        self.assertEqual(code, 1)
        self.assertIn("MISMATCH", out)

    def test_verify_hash_by_slug(self):
        p = self.dir / "pack.parquet"
        p.write_bytes(MockDatto.parquet_bytes)
        code, out, _ = run_cli("verify-hash", str(p), "--slug", SLUG)
        self.assertEqual(code, 0)
        self.assertIn("MATCH", out)

    def test_verify_hash_rejects_bad_expected(self):
        p = self.dir / "pack.parquet"
        p.write_bytes(b"x")
        code, _, err = run_cli("verify-hash", str(p), "--expected", "not-a-hash")
        self.assertEqual(code, 2)
        self.assertIn("64 hexadecimal", err)


class TestClientSurface(Base):
    def test_expected_sha_matches_manifest(self):
        c = DattoClient()
        self.assertEqual(c.expected_sha256(SLUG), MockDatto.manifest["sha256"])

    def test_invalid_slug_rejected_before_network(self):
        c = DattoClient()
        with self.assertRaises(Exception):
            c.manifest("../../etc/passwd")

    def test_stream_sha256_large_chunks(self):
        p = self.dir / "blob.bin"
        payload = os.urandom(9 * 1024 * 1024)
        p.write_bytes(payload)
        digest, size = DattoClient.stream_sha256(p)
        self.assertEqual(size, len(payload))
        self.assertEqual(digest, hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    unittest.main(verbosity=2)
