#!/usr/bin/env python3
"""Colab / Kaggle offload worker for heavy dataset batches.

This is NOT a Cloudflare Worker: it runs in a free Colab or Kaggle notebook,
downloads licensed source images one at a time, normalizes them to the Datto
schema in memory, runs the five-gate QA contract, and uploads a shard Parquet
to R2. The laptop stays idle.

Quick start (Colab)
    1. Clone the repo and install: pip install pyarrow pillow boto3
    2. Put R2_ENDPOINT, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME
       in Colab Secrets (key icon, left sidebar).
    3. python tools/cloud_workers/colab_kaggle_worker.py --job job.json --upload

Safety
    * --dry-run is the default; nothing is uploaded without --upload.
    * Shards are named <slug>-shard-000N.parquet; --final may write <slug>.parquet
      and refuses to overwrite unless --allow-overwrite is also passed.
    * A source whose license is not on the commercial allowlist is skipped and
      reported, never silently included.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

try:
    from factory_v2.qa_gate import license_ok, run_qa_gate
    from factory_v2.schema_contract import PROFILES, arrow_schema, columns_for_profile, resolve_profile
    from factory_v2.stream_packer import R2Uploader, encode_webp, hash_file, revision_now
except ImportError as exc:  # pragma: no cover - only when run outside the repo
    raise SystemExit(
        "factory_v2 not importable. Clone the datto-warehouse repo and run this file from "
        f"tools/cloud_workers/ (import error: {exc})"
    )

MAX_IMAGE_BYTES = 25 * 1024 * 1024
UA = "DattoResearchWorker/1.0 (+https://datto-warehouse.pages.dev)"


def get_secret(name: str) -> str:
    """Colab Secrets -> Kaggle Secrets -> environment. Never prints the value."""
    value = os.environ.get(name, "")
    if value:
        return value
    try:  # Colab
        from google.colab import userdata  # type: ignore

        value = userdata.get(name) or ""
        if value:
            return value
    except Exception:
        pass
    try:  # Kaggle
        from kaggle_secrets import UserSecretsClient  # type: ignore

        value = UserSecretsClient().get_secret(name) or ""
        if value:
            return value
    except Exception:
        pass
    return ""


def download_image(url: str) -> bytes | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*"})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            ctype = (res.headers.get("Content-Type") or "").lower()
            if ctype and not ctype.startswith("image/"):
                return None
            data = res.read(MAX_IMAGE_BYTES + 1)
            if len(data) > MAX_IMAGE_BYTES:
                return None
            return data
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
        return None


def _profile_fields(source: dict, profile: str) -> dict:
    out = {}
    for name, kind, _desc in PROFILES[profile]:
        value = source.get(name)
        if value is None:
            continue
        if name in ("bbox_px", "affordance_points_1000"):
            out[name] = json.dumps(value) if not isinstance(value, str) else value
        elif kind == "bool":
            out[name] = bool(value)
        elif kind == "int32":
            out[name] = int(value)
        elif kind == "float":
            out[name] = float(value)
        else:
            out[name] = str(value)[:400]
    return out


def build_shard(job: dict, out_path: Path, limit: int = 0) -> dict:
    import pyarrow as pa
    import pyarrow.parquet as pq

    slug = str(job["slug"])
    profile = resolve_profile(job.get("profile", "core"))
    schema = arrow_schema(profile)
    task = str(job.get("task") or "Describe this image and any visible interaction affordances.")
    min_rows = int(job.get("min_rows") or 1)
    sources = job.get("sources") or []
    if limit:
        sources = sources[:limit]

    writer = pq.ParquetWriter(out_path, schema, compression="zstd")
    rows = skipped_license = skipped_download = 0
    annotations = 0
    splits = {"train": 0, "val": 0, "test": 0}
    rejected: list[dict] = []
    try:
        for idx, source in enumerate(sources, 1):
            ok, norm = license_ok(source.get("license"))
            if not ok:
                skipped_license += 1
                if len(rejected) < 20:
                    rejected.append({"index": idx, "reason": f"license {norm}"})
                continue
            url = str(source.get("url") or "")
            raw = download_image(url)
            if not raw:
                skipped_download += 1
                if len(rejected) < 20:
                    rejected.append({"index": idx, "reason": "download/decode failed"})
                continue
            try:
                webp, width, height = encode_webp(raw)
            except Exception:
                skipped_download += 1
                continue
            group = str(source.get("group") or url or idx)
            split = str(source.get("split") or "").lower()
            if split not in ("train", "val", "test"):
                h = int(hashlib.sha1(group.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
                split = "train" if h < 0.8 else ("val" if h < 0.9 else "test")
            profile_fields = _profile_fields(source, profile)
            row = {
                "sample_id": str(source.get("sample_id") or f"{slug}_{idx:06d}"),
                "dataset_slug": slug,
                "source_url": url[:300],
                "license": norm,
                "attribution": str(source.get("attribution") or "")[:300],
                "kind": str(source.get("kind") or "image")[:40],
                "image_webp": webp,
                "width": int(width),
                "height": int(height),
                "image_sha256": hashlib.sha256(webp).hexdigest(),
                "annotation_count": 0,
                "annotations_json": "[]",
                "caption": str(source.get("caption") or "")[:300],
                "task": task[:400],
                "meta_json": json.dumps(
                    {
                        "source_license": source.get("license"),
                        "worker": "colab_kaggle",
                        "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        **profile_fields,
                    },
                    ensure_ascii=False,
                )[:40000],
                "split": split,
                "vlm_messages_json": "",
                **profile_fields,
            }
            writer.write_table(pa.Table.from_pylist([row], schema=schema), row_group_size=100)
            rows += 1
            annotations += 0
            splits[split] += 1
    finally:
        writer.close()

    if rows < min_rows:
        raise RuntimeError(f"REFUSING SHARD: only {rows} rows (< min_rows={min_rows})")
    return {
        "rows": rows,
        "annotations": annotations,
        "splits": splits,
        "skipped_license": skipped_license,
        "skipped_download": skipped_download,
        "rejected": rejected,
    }


def _manifest(job: dict, stats: dict, sha256: str, size: int, profile: str) -> dict:
    return {
        "slug": job["slug"],
        "title": job.get("title") or job["slug"],
        "revision": revision_now(),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "schema_version": "2.0",
        "profile": profile,
        "task_type": job.get("task_type") or "image_classification + vlm_captioning",
        "rows": stats["rows"],
        "annotations": stats["annotations"],
        "splits": stats["splits"],
        "bytes": size,
        "sha256": sha256,
        "coordinate_system": "n/a (no region annotations)" if profile == "core" else "0-1000 normalized",
        "region_annotations": "none",
        "license_summary": job.get("license_summary") or "see shard QA",
        "columns": columns_for_profile(profile),
        "shard": True,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Colab/Kaggle offload worker (dry-run by default).")
    ap.add_argument("--job", required=True)
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="explicit no-op (dry-run is the default)")
    ap.add_argument("--final", action="store_true", help="write <slug>.parquet instead of a shard key")
    ap.add_argument("--shard", type=int, default=1)
    ap.add_argument("--allow-overwrite", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default="", help="keep the shard + QA artifacts in this directory")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    job_path = Path(args.job)
    if not job_path.exists():
        print(f"error: job file not found: {job_path}", file=sys.stderr)
        return 2
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if not job.get("slug"):
        print("error: job.slug is required", file=sys.stderr)
        return 2
    profile = resolve_profile(job.get("profile", "core"))

    work = Path(args.out) if args.out else tempfile.mkdtemp(prefix=f"datto_worker_{job['slug']}_")
    work.mkdir(parents=True, exist_ok=True)
    shard_name = f"{job['slug']}-shard-{args.shard:04d}.parquet"
    out_path = work / shard_name
    try:
        stats = build_shard(job, out_path, limit=args.limit)
        qa = run_qa_gate(out_path, slug=job["slug"], profile=profile, artifacts_dir=work / "qa")
        sha256, size = hash_file(out_path)
        manifest = _manifest(job, stats, sha256, size, profile)
        result = {
            "slug": job["slug"],
            "shard": shard_name,
            "dry_run": not args.upload,
            "rows": stats["rows"],
            "skipped_license": stats["skipped_license"],
            "skipped_download": stats["skipped_download"],
            "splits": stats["splits"],
            "bytes": size,
            "sha256": sha256,
            "qa": qa.as_dict(),
            "manifest": manifest,
            "uploaded": False,
        }
        if not qa.ok:
            result["error"] = "qa_gate_failed"
            print(json.dumps(result, indent=2) if args.json else f"QA FAILED: {[g.findings for g in qa.gates]}")
            return 1

        if args.upload:
            endpoint = get_secret("R2_ENDPOINT")
            access = get_secret("R2_ACCESS_KEY_ID")
            secret = get_secret("R2_SECRET_ACCESS_KEY")
            bucket = get_secret("R2_BUCKET_NAME") or "datto-datasets"
            missing = [n for n, v in (("R2_ENDPOINT", endpoint), ("R2_ACCESS_KEY_ID", access), ("R2_SECRET_ACCESS_KEY", secret)) if not v]
            if missing:
                result["error"] = "missing secrets: " + ", ".join(missing)
            else:
                uploader = R2Uploader(bucket=bucket, endpoint=endpoint, access_key=access, secret_key=secret)
                key = f"{job['slug']}.parquet" if args.final else shard_name
                if uploader.exists(key) is not None and not args.allow_overwrite:
                    result["error"] = f"refusing to overwrite {key}; pass --allow-overwrite"
                else:
                    up_sha, up_bytes, _ = uploader.upload(out_path, key)
                    if up_sha != sha256 or up_bytes != size:
                        result["error"] = "upload_integrity_mismatch"
                    else:
                        remote = uploader.exists(key)
                        if remote != size:
                            result["error"] = f"r2_size_mismatch (local={size}, remote={remote})"
                        else:
                            uploader.put_bytes(f"{key}.manifest.json", json.dumps(manifest, indent=2).encode())
                            for path in qa.artifacts.values():
                                p = Path(path)
                                uploader.put_bytes(f"{key}.{p.name}", p.read_bytes())
                            result["uploaded"] = True
                            result["r2_key"] = key
                            result["bucket"] = bucket

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"{job['slug']}  shard={shard_name}  rows={result['rows']:,}  bytes={size:,}")
            print(f"  skipped: license={stats['skipped_license']} download={stats['skipped_download']}")
            for gate in qa.gates:
                print(f"  [{'PASS' if gate.ok else 'FAIL'}] gate {gate.gate} — {gate.name}")
            print(f"  sha256: {sha256}")
            print("  RESULT:", "PASS" if not result.get("error") else f"FAIL ({result['error']})")
        return 0 if not result.get("error") else 1
    finally:
        if not args.out:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
