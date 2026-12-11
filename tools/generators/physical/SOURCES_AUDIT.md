# Physical AI source audit (025–028)

Audit date: **2026-12-11**. Only licences on the Datto commercial allowlist are
accepted: `CC0-1.0`, `Public Domain`, `CC-BY-4.0`, `CC-BY-3.0`, `MIT`,
`Apache-2.0`, `BSD-3-Clause`, `Datto-Original-Capture`. `CC-BY-NC`, `CC-BY-ND`,
`GPL`, research-only and unknown licences are rejected.

| pack | source | licence evidence | capture type | accepted |
|---|---|---|---|---|
| 025 | `goodcoffee/Meter_Reading` (HF) | dataset card `license: apache-2.0`; per-image JSON has `synth_dial_value` | synthetic instrument renders with exact simulator readings/boxes | ✅ |
| 026 | `rltjr/pcb-defect-v2` (HF) | dataset card `license: cc-by-4.0`; 8 YOLO defect classes | tiled PCB inspection crops; synthetic defects | ✅ |
| 026 clean | `Datto-Original-Capture` | original deterministic render in `physical/common.py` | clean bare-PCB hard negatives | ✅ |
| 027 | `builddotai/Egocentric-10K-Evaluation` (HF) | dataset card `license: apache-2.0`; real head-mounted factory footage | real egocentric frames; MediaPipe hand pre-labels | ✅ |
| 028 | `shelfwise-by-form/SKUs_on_shelves_PL` (HF) | dataset card `license: cc-by-4.0`; COCO annotations | real Polish store-shelf photos, dense SKU boxes | ✅ |

## Why each source is allowed

- **025** — Apache-2.0 permits commercial use, modification and redistribution.
  The dataset ships `needle_bbox`, `casing_bbox`, `face_bbox`, a measured VQA
  answer and a numeric range for each image. It is synthetic, so the pack records
  `is_synthetic=true` and `annotation_source=simulator_ground_truth`. No real
  facility appears.
- **026** — CC-BY-4.0 with attribution. Defect boxes are YOLO ground truth, not
  model guesses. The corpus has no clean boards, so 15% of rows are original
  Datto clean-board renders, clearly marked `is_negative=true`. Mixing is
  disclosed in the pack card.
- **027** — Apache-2.0. Frames are real factory egocentric captures owned by
  Build AI. `hand_count` comes from the published Gemini-2.5 evaluation label;
  hand boxes and fingertip points are MediaPipe pre-labels, declared per row as
  `annotation_source=mediapipe_hands_v1`. They are not sold as human ground truth.
- **028** — CC-BY-4.0. Real store shelves in Poland, COCO boxes around products.
  SKU/category strings are the dataset's own category names, not OCR guesses.

## Rejected candidates (do not use)

| source | reason |
|---|---|
| `PrashantDixit0/SKU-110K`, `finedet/sku110k` | `CC-BY-NC-2.0` — non-commercial |
| Ego4D / `HuggingFaceM4/ego4d` | custom research licence; commercial use not granted |
| `Kavin60606/egocentric-affordance-dataset` | card says CC-BY-4.0 but rows are `source=youtube`; upstream video licences are unverified, so provenance is not commercially clean |
| `adnankhan-11/smart-retail-shelf-auditing-v1` | no licence tag/card; unknown |
| `kenantabak/evren-retail-logistics-warehouse-vision-suite` | wrapper over 79 third-party sets with mixed provenance; not safe as a single licence |
| `Tanishjain9/industrial-pcb-defect-detection-dataset` | MIT tag but card says “compiled from publicly available PCB datasets”; upstream chain not proven |
| Wikimedia Commons clean PCB | licence fragmentation (mostly CC-BY-SA, which is not in the allowlist); fewer than 180 clean CC-BY/CC0 files. Replaced by Datto synthetic clean boards. |

## Per-row provenance

`tools/factory_v2/qa_gate.py` writes `LICENSE_AUDIT.csv` with one row per sample:
`sample_id, source_url, license, capture_source_license, attribution`. The pack
also carries `license` and `capture_source_license` in Parquet, so a buyer can
join every image back to its origin and licence.

## Offload / disk policy

- 025 streams 1,198 source PNGs from HF one at a time; only the decoded image is
  in RAM. Edge variants are generated in memory.
- 026 streams selected tiles + YOLO labels; no source archive is stored.
- 027 reads the evaluation Parquet through HTTP range requests and processes one
  frame at a time with MediaPipe; no 1.78 GB file is saved.
- 028 downloads only the 223 MB annotation index to a temp file, then reads
  selected images from the 11.4 GB ZIP with range requests; the temp index is
  deleted.
- Production runs on the laptop are permitted only in this streaming mode. The
  Colab/Kaggle wrapper (`tools/cloud_workers/physical_offload.py`) runs the same
  generators if a cloud session is preferred.
