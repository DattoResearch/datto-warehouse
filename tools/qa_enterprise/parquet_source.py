"""Read a Parquet footer/columns from private R2 with HTTP Range requests.

No object is downloaded whole. This is used by the enterprise hard-negative
auditor so a 26-pack audit does not fill the laptop SSD.
"""

from __future__ import annotations

import os
from pathlib import Path


def r2_client():
    import boto3

    env = {}
    path = Path(__file__).resolve().parents[4] / "datto-factory" / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    endpoint = os.environ.get("R2_ENDPOINT") or env.get("R2_ENDPOINT")
    access = os.environ.get("R2_ACCESS_KEY_ID") or env.get("R2_ACCESS_KEY_ID")
    secret = os.environ.get("R2_SECRET_ACCESS_KEY") or env.get("R2_SECRET_ACCESS_KEY")
    bucket = os.environ.get("R2_BUCKET_NAME") or env.get("R2_BUCKET_NAME") or "datto-datasets"
    if not (endpoint and access and secret):
        raise RuntimeError("R2 credentials missing (R2_ENDPOINT/R2_ACCESS_KEY_ID/R2_SECRET_ACCESS_KEY)")
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access,
        aws_secret_access_key=secret,
        region_name="auto",
    )
    return client, bucket


class R2RangeFile:
    CHUNK = 8 * 1024 * 1024

    def __init__(self, key: str):
        self.client, self.bucket = r2_client()
        self.key = key
        head = self.client.head_object(Bucket=self.bucket, Key=key)
        self._size = int(head["ContentLength"])
        self._pos = 0
        self._buf = b""
        self._buf_start = 0
        self.closed = False

    @property
    def size(self) -> int:
        return self._size

    def readable(self) -> bool:
        return True

    def writable(self) -> bool:
        return False

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence == 0:
            self._pos = offset
        elif whence == 1:
            self._pos += offset
        elif whence == 2:
            self._pos = self._size + offset
        self._pos = max(0, min(self._size, self._pos))
        return self._pos

    def read(self, n: int = -1) -> bytes:
        if self._pos >= self._size:
            return b""
        if n is None or n < 0:
            n = self._size - self._pos
        if n == 0:
            return b""
        # Serve from the read-ahead buffer; pyarrow asks for many tiny ranges.
        buf_end = self._buf_start + len(self._buf)
        if self._buf and self._buf_start <= self._pos and self._pos + n <= buf_end:
            start = self._pos - self._buf_start
            data = self._buf[start : start + n]
            self._pos += len(data)
            return data
        fetch = min(self._size, self._pos + max(n, self.CHUNK))
        end = fetch - 1
        res = self.client.get_object(Bucket=self.bucket, Key=self.key, Range=f"bytes={self._pos}-{end}")
        self._buf = res["Body"].read()
        self._buf_start = self._pos
        data = self._buf[:n]
        self._pos += len(data)
        return data

    def readinto(self, buffer) -> int:
        data = self.read(len(buffer))
        buffer[: len(data)] = data
        return len(data)

    def close(self) -> None:
        self.closed = True
