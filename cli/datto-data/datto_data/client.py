"""HTTP client for datto-warehouse: public index, manifests, and verified downloads.

Only the Python standard library is required here — no requests, no pyarrow.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "https://datto-warehouse.pages.dev"
CHUNK = 8 * 1024 * 1024
UA = "datto-data/0.1 (+https://datto-warehouse.pages.dev)"


class DattoError(RuntimeError):
    """A clean, user-facing error (never a stack trace)."""

    def __init__(self, message: str, status: int | None = None, code: str | None = None):
        super().__init__(message)
        self.status = status
        self.code = code


class IntegrityError(DattoError):
    """The downloaded bytes do not match the published SHA-256."""


def _slug_ok(slug: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", slug or ""))


class DattoClient:
    def __init__(self, base_url: str | None = None, timeout: int = 60):
        self.base_url = (base_url or os.environ.get("DATTO_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------------ HTTP
    def _request(self, path: str, data: bytes | None = None, headers: dict | None = None):
        url = f"{self.base_url}{path}"
        hdrs = {"User-Agent": UA, "Accept": "application/json"}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data else "GET")
        try:
            return urllib.request.urlopen(req, timeout=self.timeout)
        except urllib.error.HTTPError as exc:
            code = None
            try:
                code = json.loads(exc.read() or b"{}").get("error")
            except Exception:
                code = None
            raise DattoError(self._explain(exc.code, code), status=exc.code, code=code) from None
        except urllib.error.URLError as exc:
            raise DattoError(f"Network error while contacting {self.base_url}: {exc.reason}") from None

    @staticmethod
    def _explain(status: int, code: str | None) -> str:
        if status in (401, 402):
            return "Payment proof missing or invalid. Pass a grant you received after paying (--grant or DATTO_GRANT_ID)."
        if status == 403:
            return "This grant does not unlock that dataset (or it expired / hit its download quota)."
        if status == 404:
            return "Not found. Check the slug with `datto list`."
        if status == 429:
            return "Rate limited by the server. Wait a minute and retry."
        if status >= 500:
            return f"Server error ({status}). Try again shortly; nothing was charged twice."
        return f"Request failed with HTTP {status}" + (f" ({code})" if code else "") + "."

    def _json(self, path: str) -> Any:
        with self._request(path) as res:
            return json.loads(res.read().decode("utf-8"))

    def _text(self, path: str) -> str:
        with self._request(path) as res:
            return res.read().decode("utf-8", "replace")

    # ---------------------------------------------------------------- public
    def index(self) -> list[dict]:
        """All 17 packs with rows / annotations / price / revision / task_type."""
        data = self._json("/data/companions_index.json")
        if isinstance(data, dict):
            data = data.get("datasets") or data.get("packs") or []
        return sorted(data, key=lambda d: d.get("slug", ""))

    def manifest(self, slug: str) -> dict:
        if not _slug_ok(slug):
            raise DattoError(f"'{slug}' is not a valid dataset slug.")
        return self._json(f"/data/companions/{slug}.manifest.json")

    def checksums(self, slug: str) -> dict:
        return self._json(f"/data/companions/{slug}.checksums.json")

    def expected_sha256(self, slug: str) -> str | None:
        try:
            return self.manifest(slug).get("sha256")
        except DattoError:
            try:
                files = self.checksums(slug).get("files") or []
                return files[0].get("sha256") if files else None
            except DattoError:
                return None

    # --------------------------------------------------------------- download
    def download(
        self,
        slug: str,
        grant: str,
        out_dir: Path,
        skip_verify: bool = False,
        with_companions: bool = False,
        progress=print,
    ) -> Path:
        if not _slug_ok(slug):
            raise DattoError(f"'{slug}' is not a valid dataset slug.")
        if not grant:
            raise DattoError("No grant supplied. Use --grant <GRANT_ID> or set DATTO_GRANT_ID.")

        expected = None if skip_verify else self.expected_sha256(slug)
        if not skip_verify and not expected:
            raise DattoError("No published SHA-256 found for this pack; rerun with --skip-verify if you accept that.")

        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / f"{slug}.parquet"
        tmp_fd, tmp_name = tempfile.mkstemp(prefix=f".{slug}.", suffix=".part", dir=out_dir)
        tmp_path = Path(tmp_name)
        os.close(tmp_fd)

        body = json.dumps({"dataset_slug": slug, "grant_id": grant}).encode()
        digest = hashlib.sha256()
        written = 0
        try:
            with self._request(
                "/api/download", data=body, headers={"Content-Type": "application/json", "Accept": "application/octet-stream"}
            ) as res, open(tmp_path, "wb") as fh:
                while True:
                    chunk = res.read(CHUNK)
                    if not chunk:
                        break
                    digest.update(chunk)
                    fh.write(chunk)
                    written += len(chunk)
                    progress(f"  · {written / 1e6:,.1f} MB", end="\r")

            actual = digest.hexdigest()
            if expected and actual != expected:
                raise IntegrityError(
                    f"SHA-256 mismatch for {slug}: the file does not match the published checksum. "
                    f"Downloaded bytes were discarded — retry, and report it with the revision "
                    f"({self.manifest(slug).get('revision', 'unknown')}) if it repeats."
                )
            os.replace(tmp_path, target)
            if with_companions:
                for suffix in ("README_SCHEMA.md", "load_sample.py", "checksums.json"):
                    try:
                        content = self._text(f"/data/companions/{slug}.{suffix}")
                        (out_dir / f"{slug}.{suffix}").write_text(content, encoding="utf-8")
                    except DattoError:
                        pass
            return target
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
