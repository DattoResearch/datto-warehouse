# Physical AI generators (025–028)

These generators produce `physical_vision_v1` packs. Source audits and rejected
candidates are in [`SOURCES_AUDIT.md`](SOURCES_AUDIT.md). Every adapter streams
images one at a time and never writes a raw source archive into the repo.

| pack | module | source | label provenance |
|---|---|---|---|
| 025 | `gauge.py` | `goodcoffee/Meter_Reading` (Apache-2.0) | simulator ground truth; glare/off variants generated in memory |
| 026 | `pcb.py` | `rltjr/pcb-defect-v2` (CC-BY-4.0) + Datto clean renders | YOLO boxes + deterministic clean-board hard negatives |
| 027 | `egocentric.py` | `builddotai/Egocentric-10K-Evaluation` (Apache-2.0) | MediaPipe hand pre-labels; published hand-count label retained in meta |
| 028 | `shelf.py` | `shelfwise-by-form/SKUs_on_shelves_PL` (CC-BY-4.0) | COCO product boxes + category names |

## Build

```bash
# one pack, QA only (no upload)
python tools/generators/build_pack.py --pack 025 --dry-run

# one pack, full QA -> HF sample -> R2 -> product + companions
python tools/generators/build_pack.py --pack 025 --publish

# documented production batches
python tools/generators/build_pack.py --batch 3a --publish
python tools/generators/build_pack.py --batch 3b --publish
```

027 needs MediaPipe; with the factory venv use a separate Python 3.11 env:

```bash
uv run --python 3.11 --with mediapipe --with pyarrow --with pillow --with numpy \
  --with huggingface-hub --with boto3 python tools/generators/build_pack.py --pack 027 --publish
```

## Safety rules

- **No raw archive retained.** 025 streams 1,198 PNGs; 026 streams tiles + labels;
  027 reads the evaluation Parquet by HTTP range; 028 streams the 223 MB
  annotation index to `tempfile` and deletes it, then reads selected ZIP members.
- **Perceptual split safety.** 026 clusters near-duplicate tiles with union-find
  (Hamming ≤5) on the *final WebP* before assigning train/val/test.
- **Licence provenance per row.** `license`, `capture_source_license`,
  `source_url` and `attribution` are in Parquet; `LICENSE_AUDIT.csv` has one line
  per sample.
- **No invented readings.** 025 `sensor_reading_value` is parsed from the source
  VQA answer; `off` variants carry `null` and `reading_status=off`. 027 marks
  MediaPipe boxes as model pre-labels, not human ground truth.
