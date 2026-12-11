# Cloud Offload Workers (Colab / Kaggle)

Heavy image batches do **not** belong on a laptop or on a Cloudflare Worker
(CPU/RAM limits). These templates run on free Google Colab or Kaggle notebooks,
stream licensed images one at a time, normalize to the Datto schema, run the
same five-gate QA, and upload a Parquet shard to R2.

| file | purpose |
|---|---|
| `colab_kaggle_worker.py` | standalone worker: job JSON → shard Parquet → QA → R2 |
| `README.md` | this guide |

## 1. Notebook setup

```python
!git clone https://github.com/<org>/datto-warehouse.git
%cd datto-warehouse
!pip install -q pyarrow pillow boto3
```

Colab: open **Secrets** (key icon) and add

| secret | value |
|---|---|
| `R2_ENDPOINT` | `https://<account>.r2.cloudflarestorage.com` |
| `R2_ACCESS_KEY_ID` | R2 access key |
| `R2_SECRET_ACCESS_KEY` | R2 secret |
| `R2_BUCKET_NAME` | target bucket (never assume the default) |

Kaggle: **Add-ons → Secrets**, same names. The worker checks Colab secrets,
then Kaggle secrets, then environment variables. Values are never printed.

## 2. Job file

```json
{
  "slug": "retail-shelf-mini-01",
  "title": "Retail Shelf Mini Pack 01",
  "profile": "physical_vision_v1",
  "task_type": "image_classification + vlm_captioning",
  "min_rows": 40,
  "license_summary": "CC-BY-4.0",
  "task": "Classify the shelf scene and describe the visible products.",
  "sources": [
    {
      "url": "https://upload.wikimedia.org/.../shelf.jpg",
      "license": "CC-BY-4.0",
      "attribution": "Author — via Wikimedia Commons",
      "caption": "Supermarket shelf with cereal boxes",
      "physical_domain": "logistics",
      "sensor_reading_value": 22.5,
      "sensor_unit": "C",
      "tolerance_pct": 2.0
    }
  ]
}
```

Every source must carry a license from the commercial allowlist. Anything else
is skipped and counted in `skipped_license`; downloads that fail are counted in
`skipped_download`. No rows are invented.

## 3. Run

```python
!python tools/cloud_workers/colab_kaggle_worker.py --job job.json --dry-run
```

Dry-run builds the shard in `/tmp`, runs all five gates, prints the SHA-256, then
deletes the shard. When it is clean:

```python
!python tools/cloud_workers/colab_kaggle_worker.py --job job.json \
    --upload --shard 1 --out ./build
```

This writes `<slug>-shard-0001.parquet` plus QA artifacts. Never write
`<slug>.parquet` from a notebook unless you are deliberately replacing the live
pack: use `--final` and only after `--allow-overwrite` review.

## 4. Merge shards

After N shards, download them to the factory machine (or stream from R2), then
run `stream_packer.py` on the merged Parquet:

```bash
python tools/factory_v2/qa_gate.py --parquet merged.parquet --slug <slug> --out ./qa
python tools/factory_v2/stream_packer.py --input merged.parquet --slug <slug> --upload
```

The merge step is intentionally explicit: QA is re-run on the **whole** pack, so
leakage between shards cannot slip through.

## Physical AI packs (025–028)

`physical_offload.py` is the ready Colab/Kaggle runner for the four Physical AI
generators. It streams one source image at a time; no source archive is saved.

```python
!pip install -q pyarrow pillow boto3 huggingface_hub ijson remotezip
# 027 only:
!pip install -q mediapipe numpy

!python tools/cloud_workers/physical_offload.py --pack 025 --upload
!python tools/cloud_workers/physical_offload.py --pack 026 --upload
!python tools/cloud_workers/physical_offload.py --pack 027 --upload
!python tools/cloud_workers/physical_offload.py --pack 028 --upload
```

Set `R2_ENDPOINT`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`
and `HF_TOKEN` as Colab/Kaggle Secrets. The script prints only row counts, SHA,
QA status and upload status. Run `--pack 025 --limit 50` first to verify the
session; omit `--upload` for a dry-run.

Source and licence audit: `tools/generators/physical/SOURCES_AUDIT.md`.

## Notes

* Free Colab disconnects after idle periods; run a shard per session and keep
  `--shard N` monotonic.
* Kaggle's 20 GB disk is not used: images stay in memory, the shard lives in
  `/tmp` and is deleted unless `--out` is passed.
* Wikimedia Commons is the default legal source; respect its rate limits (one
  request at a time, no bursts) and never bypass a paywall or robots policy.
* This is not a Cloudflare Worker. Cloudflare Worker CPU/RAM limits cannot
  decode and re-encode thousands of images; only metadata/hash jobs belong there.
