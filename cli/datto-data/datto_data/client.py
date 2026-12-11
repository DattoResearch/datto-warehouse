"""HTTP client for datto-warehouse: public index, manifests, verified downloads.

Only the Python standard library is required here — no requests, no pyarrow.
Every byte that touches disk is streamed in 8 MB chunks and hashed on the fly.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from . import config

DEFAULT_BASE_URL = config.DEFAULT_BASE_URL
CHUNK = config.CHUNK_SIZE
UA = config.USER_AGENT


class DattoError(RuntimeError):
    """A clean, user-facing error (never a stack trace)."""

    def __init__(self, message: str, status: int | None = None, code: str | None = None):
        super().__init__(message)
        self.status = status
        self.code = code


class IntegrityError(DattoError):
    """The downloaded bytes do not match the published SHA-256."""


def _slug_ok(slug: str) -> bool:
    return bool(re.fullmatch(config.SLUG_PATTERN, slug or ""))


class DattoClient:
    def __init__(self, base_url: str | None = None, timeout: int = config.HTTP_TIMEOUT):
        self.base_url = (
            base_url or os.environ.get(config.ENV_BASE_URL) or DEFAULT_BASE_URL
        ).rstrip("/")
        self.timeout = timeout

    # ------------------------------------------------------------------ HTTP
    def _request(self, path: str, data: bytes | None = None, headers: dict | None = None):
        url = f"{self.base_url}{path}"
        hdrs = {"User-Agent": UA, "Accept": "application/json"}
        if headers:
            hdrs.update(headers)
        req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data else "GET")
        last_error: Exception | None = None
        for attempt in range(config.MAX_RETRIES + 1):
            try:
                return urllib.request.urlopen(req, timeout=self.timeout)
            except urllib.error.HTTPError as exc:
                code = None
                try:
                    payload = json.loads(exc.read() or b"{}")
                    code = payload.get("error") if isinstance(payload, dict) else None
                except Exception:
                    code = None
                if exc.code in config.RETRY_STATUS and attempt < config.MAX_RETRIES:
                    time.sleep(self._retry_delay(attempt, exc.headers.get("Retry-After")))
                    last_error = exc
                    continue
                raise DattoError(self._explain(exc.code, code), status=exc.code, code=code) from None
            except urllib.error.URLError as exc:
                last_error = exc
                if attempt < config.MAX_RETRIES:
                    time.sleep(self._retry_delay(attempt, None))
                    continue
                raise DattoError(f"Network error while contacting {self.base_url}: {exc.reason}") from None
            except (TimeoutError, ConnectionError) as exc:
                last_error = exc
                if attempt < config.MAX_RETRIES:
                    time.sleep(self._retry_delay(attempt, None))
                    continue
                raise DattoError(f"Network error while contacting {self.base_url}: {type(exc).__name__}") from None
        raise DattoError(f"Request failed after retries: {last_error}")

    @staticmethod
    def _retry_delay(attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return max(0.0, min(30.0, float(retry_after)))
            except ValueError:
                pass
        return config.BACKOFF_BASE * (2 ** attempt)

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
            raw = res.read(config.MAX_JSON_BYTES + 1)
            if len(raw) > config.MAX_JSON_BYTES:
                raise DattoError("Response too large for a metadata document.")
            return json.loads(raw.decode("utf-8"))

    def _text(self, path: str) -> str:
        with self._request(path) as res:
            return res.read().decode("utf-8", "replace")

    # ---------------------------------------------------------------- public
    def index(self) -> list[dict]:
        """Companion index: rows / annotations / price / revision / task_type."""
        data = self._json("/data/companions_index.json")
        if isinstance(data, dict):
            data = data.get("datasets") or data.get("packs") or []
        return sorted(data, key=lambda d: d.get("slug", ""))

    def catalog(self) -> dict:
        """Public catalog (titles, pillars, prices, row counts). Optional."""
        data = self._json("/data/datasets.json")
        return data if isinstance(data, dict) else {"datasets": data or []}

    def manifest(self, slug: str) -> dict:
        if not _slug_ok(slug):
            raise DattoError(f"'{slug}' is not a valid dataset slug.")
        return self._json(f"/data/companions/{slug}.manifest.json")

    def checksums(self, slug: str) -> dict:
        if not _slug_ok(slug):
            raise DattoError(f"'{slug}' is not a valid dataset slug.")
        return self._json(f"/data/companions/{slug}.checksums.json")

    def schema_card(self, slug: str) -> str:
        if not _slug_ok(slug):
            raise DattoError(f"'{slug}' is not a valid dataset slug.")
        return self._text(f"/data/companions/{slug}.README_SCHEMA.md")

    def expected_sha256(self, slug: str) -> str | None:
        try:
            return self.manifest(slug).get("sha256")
        except DattoError:
            try:
                files = self.checksums(slug).get("files") or []
                return files[0].get("sha256") if files else None
            except DattoError:
                return None

    # ------------------------------------------------------------------ hash
    @staticmethod
    def stream_sha256(path: str | Path, chunk_size: int = CHUNK) -> tuple[str, int]:
        """SHA-256 of a local file without ever holding it in memory."""
        digest = hashlib.sha256()
        size = 0
        with open(path, "rb") as fh:
            while True:
                chunk = fh.read(chunk_size)
                if not chunk:
                    break
                digest.update(chunk)
                size += len(chunk)
        return digest.hexdigest(), size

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

        manifest = None
        expected = None
        expected_bytes = 0
        if not skip_verify:
            try:
                manifest = self.manifest(slug)
            except DattoError:
                manifest = None
            expected = (manifest or {}).get("sha256")
            expected_bytes = int((manifest or {}).get("bytes") or 0)
            if not expected:
                raise DattoError(
                    "No published SHA-256 found for this pack; rerun with --skip-verify if you accept that."
                )

        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / f"{slug}.parquet"
        part = out_dir / f"{slug}.parquet.part"
        part.unlink(missing_ok=True)

        body = json.dumps({"dataset_slug": slug, "grant_id": grant}).encode()
        digest = hashlib.sha256()
        written = 0
        try:
            with self._request(
                "/api/download",
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/octet-stream",
                },
            ) as res, open(part, "wb") as fh:
                total = expected_bytes or int(res.headers.get("Content-Length") or 0)
                while True:
                    chunk = res.read(CHUNK)
                    if not chunk:
                        break
                    digest.update(chunk)
                    fh.write(chunk)
                    written += len(chunk)
                    if total:
                        pct = min(100.0, written * 100.0 / total)
                        progress(f"  · {written / 1e6:,.1f} / {total / 1e6:,.1f} MB ({pct:.0f}%)", end="\r")
                    else:
                        progress(f"  · {written / 1e6:,.1f} MB", end="\r")
            progress("", end="\n")

            actual = digest.hexdigest()
            if expected and actual != expected:
                part.unlink(missing_ok=True)
                raise IntegrityError(
                    f"SHA-256 mismatch for {slug}.\n"
                    f"  expected: {expected}\n"
                    f"  actual  : {actual}\n"
                    "The corrupt .part file was deleted. Retry, and report the revision "
                    f"({(manifest or {}).get('revision', 'unknown')}) if it repeats."
                )
            os.replace(part, target)
            if with_companions:
                for suffix in ("README_SCHEMA.md", "load_sample.py", "checksums.json"):
                    try:
                        content = self._text(f"/data/companions/{slug}.{suffix}")
                        (out_dir / f"{slug}.{suffix}").write_text(content, encoding="utf-8")
                    except DattoError:
                        pass
            return target
        except (http.client.IncompleteRead, OSError) as exc:
            part.unlink(missing_ok=True)
            raise DattoError(f"Download interrupted ({type(exc).__name__}). Nothing was kept; retry.") from None
        finally:
            if part.exists() and part.stat().st_size == 0:
                part.unlink(missing_ok=True)
