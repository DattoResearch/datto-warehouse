# Industrial Gauges & Meter Telemetry (CC0/CC-BY) — schema card

`industrial-gauge-meter-telemetry-cv` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **2,369** |
| Annotations | **0** |
| Size | 265.3 MB |
| Task | `image_classification + vlm_captioning` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | CC0 / Public Domain / CC-BY |
| SHA-256 | `c1c47e374ca5554e55149faed22ac55b3b34af5bd5526fe1c2650d133313c8ef` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 237 | 10.0% |
| `train` | 1,895 | 80.0% |
| `val` | 237 | 10.0% |

## Columns

| column | type | meaning |
|---|---|---|
| `sample_id` | string | stable unique row id |
| `dataset_slug` | string | pack slug this row belongs to |
| `source_url` | string | public origin of the page / image / render |
| `license` | string | source license (CC0/PD/CC-BY/MIT/…) |
| `attribution` | string | attribution text kept from the source |
| `kind` | string | `ui` | `image` | `doc` |
| `image_webp` | binary | WebP image bytes (longest edge <= 1024 px) |
| `width` | int32 | image width in pixels |
| `height` | int32 | image height in pixels |
| `image_sha256` | string | sha256 of image_webp (dedupe key) |
| `annotation_count` | int32 | number of annotations in this row |
| `annotations_json` | string | JSON list of annotations (bbox_1000, point_1000, instruction, …) |
| `caption` | string | short factual caption in natural language |
| `task` | string | natural-language task instruction for the row |
| `meta_json` | string | task metadata (structured_extraction, qa_pairs, taxonomy, …) |
| `split` | string | train / val / test (group-safe) |
| `vlm_messages_json` | string | ready-to-use VLM turns using <point>[[x,y]]</point> <box>[[x1,y1,x2,y2]]</box> |

## Region annotations

This pack ships **no bounding boxes**: the source provides no region ground truth, so none is invented. `meta_json.region_annotations = "none"`. Use it for classification + captioning.

## Verify before you train

```bash
sha256sum industrial-gauge-meter-telemetry-cv.parquet      # compare with industrial-gauge-meter-telemetry-cv.checksums.json
python industrial-gauge-meter-telemetry-cv.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
