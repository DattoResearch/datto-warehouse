#!/usr/bin/env python3
"""Colab / Kaggle runner for Physical AI packs 025–028.

This is intentionally a thin wrapper around `tools/generators/build_pack.py`:
the generators already stream source images one at a time and the packer writes
one temporary Parquet. No raw dataset is copied into the repo.

Colab / Kaggle
    !pip install -q pyarrow pillow boto3 huggingface_hub ijson remotezip
    # 027 only: !pip install -q mediapipe numpy
    !python tools/cloud_workers/physical_offload.py --pack 025 --upload
    !python tools/cloud_workers/physical_offload.py --pack 026 --upload
    !python tools/cloud_workers/physical_offload.py --pack 027 --upload
    !python tools/cloud_workers/physical_offload.py --pack 028 --upload

Credentials come from Colab/Kaggle Secrets or the environment:
R2_ENDPOINT, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME, HF_TOKEN.
Values are never printed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS / "generators"))
from build_pack import BATCHES, PACKS, build_one  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Physical AI offload runner (dry-run by default).")
    ap.add_argument("--pack", choices=["025", "026", "027", "028"], default="")
    ap.add_argument("--batch", choices=["3a", "3b"], default="")
    ap.add_argument("--upload", action="store_true", help="publish to HF sample + R2; default is dry-run")
    ap.add_argument("--allow-overwrite", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    keys = [args.pack] if args.pack else (BATCHES.get(args.batch) or [])
    if not keys:
        ap.error("pass --pack or --batch")
    results = []
    for key in keys:
        print(f"\n=== physical {key} {PACKS[key]['slug']} ===", flush=True)
        result = build_one(key, publish=args.upload, limit=args.limit, allow_overwrite=args.allow_overwrite)
        results.append(result)
        if args.json:
            print(json.dumps(result, indent=2, default=str))
        else:
            print({k: result.get(k) for k in ("slug", "rows", "annotations", "bytes", "sha256", "qa_pass", "uploaded", "error") if k in result})
    return 0 if all(r.get("qa_pass", True) and not r.get("error") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
