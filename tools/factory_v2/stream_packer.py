"""Zero-disk parquet packer: JSONL records -> WebP parquet -> QA -> R2.

Guarantees
* images are decoded and re-encoded in memory (one at a time), never written raw;
* the Parquet is written once to a TemporaryDirectory, hashed and uploaded in
  8 MB chunks, then deleted unless the caller explicitly keeps it;
* `--dry-run` is the default: nothing is uploaded and no production object is
  overwritten;
* every upload is preceded by the five-gate QA contract and a HEAD check, and
  followed by a ContentLength comparison.

Usage
    python tools/factory_v2/stream_packer.py --input records.jsonl \
        --slug my-pack --profile digital_gui_v2 --out ./qa --dry-run
    python tools/factory_v2/stream_packer.py --input pack.parquet --slug my-pack --upload
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable

TOOLS = Path(__file__).resolve().parents[1]
REPO = TOOLS.parent

try:
    from .qa_gate import run_qa_gate
    from .schema_contract import (
        CONTENT_COLUMNS,
        PROFILES,
        arrow_schema,
        columns_for_profile,
        resolve_profile,
    )
except ImportError:  # direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from qa_gate import run_qa_gate  # type: ignore
    from schema_contract import (  # type: ignore
        CONTENT_COLUMNS,
        PROFILES,
        arrow_schema,
        columns_for_profile,
        resolve_profile,
    )

CHUNK = 8 * 1024 * 1024
ROW_GROUP = 100
WEBP_QUALITY = 82
MAX_EDGE = 1024
COORD_SYSTEM = "0-1000 normalized, origin top-left"


def revision_now() -> str:
    iso = date.today().isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def encode_webp(raw: bytes, quality: int = WEBP_QUALITY, max_edge: int = MAX_EDGE) -> tuple[bytes, int, int]:
    from PIL import Image

    im = Image.open(io.BytesIO(raw))
    im.load()
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    w, h = im.size
    scale = min(1.0, max_edge / max(w, h))
    if scale < 1.0:
        im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="WEBP", quality=quality, method=4)
    return buf.getvalue(), im.width, im.height


def deterministic_split(key: str) -> str:
    bucket = int(hashlib.sha1(str(key).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    if bucket < 0.8:
        return "train"
    if bucket < 0.9:
        return "val"
    return "test"


def _json_field(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def _read_image(rec: dict, base_dir: Path) -> bytes | None:
    if isinstance(rec.get("image_bytes"), (bytes, bytearray)):
        return bytes(rec["image_bytes"])
    if rec.get("image_b64"):
        try:
            return base64.b64decode(str(rec["image_b64"]))
        except Exception:
            return None
    if rec.get("image_file"):
        path = Path(str(rec["image_file"]))
        if not path.is_absolute():
            path = base_dir / path
        try:
            return path.read_bytes()
        except OSError:
            return None
    return None


def normalize_record(rec: dict, *, slug: str, profile: str, ordinal: int, base_dir: Path) -> dict | None:
    pre = rec.get("image_webp")
    if isinstance(pre, (bytes, bytearray)):
        webp = bytes(pre)
        try:
            from PIL import Image

            im = Image.open(io.BytesIO(webp))
            width, height = im.size
        except Exception:
            return None
    else:
        raw = _read_image(rec, base_dir)
        if not raw:
            return None
        try:
            webp, width, height = encode_webp(raw)
        except Exception:
            return None
    sid = str(rec.get("sample_id") or f"{slug}_{ordinal:06d}")
    anns = rec.get("annotations") or []
    if not isinstance(anns, list):
        anns = []
    split = str(rec.get("split") or "").strip().lower()
    if split not in ("train", "val", "test"):
        split = deterministic_split(str(rec.get("source_url") or sid))
    meta = dict(rec.get("meta") or {})
    row = {
        "sample_id": sid,
        "dataset_slug": slug,
        "source_url": str(rec.get("source_url") or "")[:300],
        "license": str(rec.get("license") or "")[:120],
        "attribution": str(rec.get("attribution") or "")[:300],
        "kind": str(rec.get("kind") or "image")[:40],
        "image_webp": webp,
        "width": int(width),
        "height": int(height),
        "image_sha256": hashlib.sha256(webp).hexdigest(),
        "annotation_count": len(anns),
        "annotations_json": json.dumps(anns, ensure_ascii=False),
        "caption": str(rec.get("caption") or "")[:300],
        "task": str(rec.get("task") or "")[:400],
        "meta_json": json.dumps(meta, ensure_ascii=False)[:40000],
        "split": split,
        "vlm_messages_json": json.dumps(rec.get("vlm_messages") or [], ensure_ascii=False)
        if rec.get("vlm_messages")
        else "",
    }
    if profile != "core":
        for name, _kind, _desc in PROFILES[profile]:
            value = rec.get(name)
            if value is None and isinstance(rec.get("meta"), dict):
                value = rec["meta"].get(name)
            if name in ("bbox_px", "affordance_points_1000", "table_cells_json"):
                row[name] = _json_field(value)
            elif _kind == "bool":
                row[name] = bool(value) if value is not None else False
            elif _kind in ("int32",):
                row[name] = int(value) if value not in (None, "") else 0
            elif _kind == "float":
                row[name] = float(value) if value not in (None, "") else 0.0
            else:
                row[name] = str(value or "")[:400]
            if value is not None and isinstance(rec.get("meta"), dict):
                meta[name] = value
        row["meta_json"] = json.dumps(meta, ensure_ascii=False)[:40000]
    return row


def iter_jsonl(path: Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                yield value


def build_parquet(
    records: Iterable[dict],
    out_path: Path,
    *,
    slug: str,
    profile: str,
    limit: int = 0,
    base_dir: Path | None = None,
) -> dict:
    import pyarrow as pa
    import pyarrow.parquet as pq

    schema = arrow_schema(profile)
    profile = resolve_profile(profile)
    base_dir = base_dir or Path(".")
    writer = pq.ParquetWriter(out_path, schema, compression="zstd")
    rows = annotations = rejected = 0
    splits = {"train": 0, "val": 0, "test": 0}
    try:
        for rec in records:
            if limit and rows >= limit:
                break
            row = normalize_record(rec, slug=slug, profile=profile, ordinal=rows + 1, base_dir=base_dir)
            if row is None:
                rejected += 1
                continue
            writer.write_table(pa.Table.from_pylist([row], schema=schema), row_group_size=ROW_GROUP)
            rows += 1
            annotations += int(row["annotation_count"])
            splits[row["split"]] = splits.get(row["split"], 0) + 1
    finally:
        writer.close()
    return {"rows": rows, "annotations": annotations, "rejected": rejected, "splits": splits}


def hash_file(path: Path, chunk_size: int = CHUNK) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


class R2Uploader:
    """Custom multipart upload: 8 MB parts, SHA-256 computed in the same pass."""

    def __init__(self, *, bucket: str, endpoint: str, access_key: str, secret_key: str, chunk_size: int = CHUNK):
        import boto3

        self.bucket = bucket
        self.chunk_size = chunk_size
        self.s3 = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name="auto",
        )

    def exists(self, key: str) -> int | None:
        try:
            return int(self.s3.head_object(Bucket=self.bucket, Key=key)["ContentLength"])
        except Exception:
            return None

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/json") -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)

    def upload(self, path: Path, key: str, content_type: str = "application/octet-stream") -> tuple[str, int, str]:
        size = path.stat().st_size
        if size <= 0:
            raise RuntimeError("refusing to upload a zero-byte file")
        created = self.s3.create_multipart_upload(Bucket=self.bucket, Key=key, ContentType=content_type)
        upload_id = created["UploadId"]
        parts = []
        digest = hashlib.sha256()
        written = 0
        try:
            with path.open("rb") as fh:
                part_number = 1
                while True:
                    buffer = fh.read(self.chunk_size)
                    if not buffer:
                        break
                    digest.update(buffer)
                    written += len(buffer)
                    resp = self.s3.upload_part(
                        Bucket=self.bucket,
                        Key=key,
                        UploadId=upload_id,
                        PartNumber=part_number,
                        Body=buffer,
                    )
                    parts.append({"PartNumber": part_number, "ETag": resp["ETag"]})
                    part_number += 1
            self.s3.complete_multipart_upload(
                Bucket=self.bucket,
                Key=key,
                UploadId=upload_id,
                MultipartUpload={"Parts": parts},
            )
        except Exception:
            try:
                self.s3.abort_multipart_upload(Bucket=self.bucket, Key=key, UploadId=upload_id)
            except Exception:
                pass
            raise
        return digest.hexdigest(), written, str(upload_id)


def _r2_from_env(env_file: str = "") -> dict:
    sys.path.insert(0, str(TOOLS))
    try:
        from infra_sync import parse_env_file, resolve_env_file

        parsed = parse_env_file(resolve_env_file(env_file))
    except Exception:
        parsed = None

    def pick(name: str, default: str = "") -> str:
        return os.environ.get(name) or (parsed.get(name) if parsed else "") or default

    return {
        "bucket": pick("R2_BUCKET_NAME", "datto-datasets"),
        "endpoint": pick("R2_ENDPOINT"),
        "access_key": pick("R2_ACCESS_KEY_ID"),
        "secret_key": pick("R2_SECRET_ACCESS_KEY"),
    }


def _manifest(
    *,
    slug: str,
    title: str,
    profile: str,
    rows: int,
    annotations: int,
    splits: dict,
    size: int,
    sha256: str,
    license_summary: str,
    task_type: str,
) -> dict:
    return {
        "slug": slug,
        "title": title,
        "revision": revision_now(),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "schema_version": "2.0",
        "profile": profile,
        "task_type": task_type,
        "rows": rows,
        "annotations": annotations,
        "splits": splits,
        "bytes": size,
        "sha256": sha256,
        "r2_key": f"{slug}.parquet",
        "coordinate_system": COORD_SYSTEM,
        "region_annotations": "bbox_1000 + point_1000",
        "license_summary": license_summary,
        "columns": columns_for_profile(profile),
    }


def pack(
    input_source: Any,
    *,
    slug: str,
    title: str = "",
    profile: str = "core",
    out_dir: str | Path | None = None,
    upload: bool = False,
    allow_overwrite: bool = False,
    keep_parquet: str | Path | None = None,
    min_rows: int = 1,
    limit: int = 0,
    bucket: str = "",
    env_file: str = "",
    task_type: str = "vision_grounding",
    license_summary: str = "",
) -> dict:
    profile = resolve_profile(profile)
    is_path = isinstance(input_source, (str, Path))
    input_path = Path(input_source) if is_path else None
    if input_path is not None and not input_path.exists():
        raise FileNotFoundError(str(input_path))
    out_path = Path(out_dir) if out_dir else Path(tempfile.gettempdir()) / "datto_qa" / slug
    out_path.mkdir(parents=True, exist_ok=True)
    artifacts_dir = out_path / "qa"

    temp_dir = None
    source_parquet: Path
    try:
        if input_path is not None and input_path.suffix.lower() == ".parquet":
            source_parquet = input_path
            build_stats = {}
        else:
            temp_dir = tempfile.mkdtemp(prefix=f"datto_v2_{slug}_pack_")
            source_parquet = Path(temp_dir) / "full.parquet"
            records = iter_jsonl(input_path) if input_path is not None else input_source
            build_stats = build_parquet(
                records,
                source_parquet,
                slug=slug,
                profile=profile,
                limit=limit,
                base_dir=input_path.parent if input_path is not None else Path("."),
            )
            if build_stats["rows"] < min_rows:
                raise RuntimeError(
                    f"REFUSING TO PACK {slug}: only {build_stats['rows']} rows (< min_rows={min_rows})"
                )

        qa = run_qa_gate(
            source_parquet,
            slug=slug,
            profile=profile,
            license_summary=license_summary,
            artifacts_dir=artifacts_dir,
        )
        sha256, size = hash_file(source_parquet)
        geometry = next((g for g in qa.gates if g.gate == 2), None)
        annotation_total = int((geometry.stats.get("annotations") if geometry else 0) or 0)
        # A second pass guarantees the sha we publish is the sha on disk now,
        # not a value computed while the writer was still flushing.
        manifest = _manifest(
            slug=slug,
            title=title or slug,
            profile=profile,
            rows=qa.rows,
            annotations=annotation_total,
            splits=build_stats.get("splits", {}),
            size=size,
            sha256=sha256,
            license_summary=qa.license_summary,
            task_type=task_type,
        )

        result = {
            "slug": slug,
            "dry_run": not upload,
            "profile": profile,
            "rows": qa.rows,
            "annotations": annotation_total,
            "splits": build_stats.get("splits", {}),
            "bytes": size,
            "sha256": sha256,
            "parquet": str(source_parquet),
            "artifacts": qa.artifacts,
            "qa": qa.as_dict(),
            "manifest": manifest,
            "uploaded": False,
        }

        if keep_parquet:
            target = Path(keep_parquet)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_parquet, target)
            result["kept_parquet"] = str(target)

        if not qa.ok:
            result["error"] = "qa_gate_failed"
            return result
        if not upload:
            return result

        cfg = _r2_from_env(env_file)
        if bucket:
            cfg["bucket"] = bucket
        missing = [k for k in ("endpoint", "access_key", "secret_key") if not cfg.get(k)]
        if missing:
            result["error"] = "missing_r2_credentials: " + ", ".join(missing)
            return result

        uploader = R2Uploader(
            bucket=cfg["bucket"],
            endpoint=cfg["endpoint"],
            access_key=cfg["access_key"],
            secret_key=cfg["secret_key"],
        )
        existing = uploader.exists(f"{slug}.parquet")
        if existing is not None and not allow_overwrite:
            result["error"] = f"refusing to overwrite existing R2 object ({existing} bytes); pass --allow-overwrite"
            return result

        uploaded_sha, uploaded_bytes, _upload_id = uploader.upload(source_parquet, f"{slug}.parquet")
        if uploaded_sha != sha256 or uploaded_bytes != size:
            result["error"] = "upload_integrity_mismatch"
            return result
        remote = uploader.exists(f"{slug}.parquet")
        if remote != size:
            result["error"] = f"r2_size_mismatch (local={size}, remote={remote})"
            return result

        for path in qa.artifacts.values():
            p = Path(path)
            uploader.put_bytes(
                f"{slug}.{p.name}",
                p.read_bytes(),
                "application/json" if p.suffix == ".json" else "text/csv",
            )
        uploader.put_bytes(f"{slug}.manifest.json", json.dumps(manifest, indent=2).encode(), "application/json")
        result["uploaded"] = True
        result["r2_bytes"] = remote
        result["bucket"] = cfg["bucket"]

        companions = _run_companions(slug, allow_create=True)
        result["companions_ok"] = companions.returncode == 0
        result["companions_output"] = (companions.stdout or companions.stderr or "")[-2000:]
        return result
    finally:
        if temp_dir:
            shutil.rmtree(temp_dir, ignore_errors=True)


def _run_companions(slug: str, allow_create: bool = False) -> subprocess.CompletedProcess:
    factory = Path(os.environ.get("DATTO_FACTORY", str(REPO.parents[1] / "datto-factory")))
    product = factory / "products" / slug
    if allow_create and not (product / "config.json").exists():
        product.mkdir(parents=True, exist_ok=True)
        (product / "config.json").write_text(
            json.dumps({"slug": slug, "title": slug, "price_usd": 0, "license": "Datto-Original-Capture"}, indent=2),
            encoding="utf-8",
        )
        (product / "state.json").write_text(json.dumps({"stage": "PACKAGED", "metrics": {}}), encoding="utf-8")
    env = {**os.environ, "DATTO_FACTORY": str(factory)}
    return subprocess.run(
        [sys.executable, str(TOOLS / "build_companions.py"), "--only", slug],
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )


def _print_result(result: dict) -> None:
    mode = "DRY RUN (nothing uploaded)" if result.get("dry_run") else "UPLOAD"
    print(f"{result['slug']}  {mode}  rows={result['rows']:,}  bytes={result['bytes']:,}")
    print(f"  sha256: {result['sha256']}")
    for gate in result["qa"]["gates"]:
        print(f"  [{'PASS' if gate['ok'] else 'FAIL'}] gate {gate['gate']} — {gate['name']}")
        for finding in gate.get("findings", [])[:5]:
            print(f"         · {finding}")
    if result.get("artifacts"):
        print("  artifacts:", ", ".join(Path(p).name for p in result["artifacts"].values()))
    if result.get("error"):
        print("  ERROR:", result["error"])
    print("\nRESULT:", "PASS" if result["qa"]["pass"] and not result.get("error") else "FAIL")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Universal zero-disk packer (dry-run by default).")
    ap.add_argument("--input", required=True, help="records.jsonl or an existing .parquet")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--profile", default="core")
    ap.add_argument("--out", default="", help="directory for QA artifacts and the manifest")
    ap.add_argument("--upload", action="store_true", help="actually upload to R2 (default: dry-run)")
    ap.add_argument("--allow-overwrite", action="store_true")
    ap.add_argument("--keep-parquet", default="", help="explicitly copy the pack here before cleanup")
    ap.add_argument("--min-rows", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--bucket", default="")
    ap.add_argument("--env-file", default="")
    ap.add_argument("--task-type", default="vision_grounding")
    ap.add_argument("--license-summary", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        result = pack(
            args.input,
            slug=args.slug,
            title=args.title,
            profile=args.profile,
            out_dir=args.out or None,
            upload=args.upload,
            allow_overwrite=args.allow_overwrite,
            keep_parquet=args.keep_parquet or None,
            min_rows=args.min_rows,
            limit=args.limit,
            bucket=args.bucket,
            env_file=args.env_file,
            task_type=args.task_type,
            license_summary=args.license_summary,
        )
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print_result(result)
    return 0 if result["qa"]["pass"] and not result.get("error") else 1


if __name__ == "__main__":
    sys.exit(main())
