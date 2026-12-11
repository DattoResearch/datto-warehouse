# Traffic Signs & Urban Street Scenes (CC0/CC-BY) — schema card

`traffic-road-sign-urban-vision` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **330** |
| Annotations | **0** |
| Size | 43.1 MB |
| Task | `image_classification + vlm_captioning` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | CC0 / Public Domain / CC-BY |
| SHA-256 | `f496545e1dff8a88b4550f38434d9ccd2386218d2b0c3c67d080e6412182e203` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 31 | 9.4% |
| `train` | 268 | 81.2% |
| `val` | 31 | 9.4% |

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
sha256sum traffic-road-sign-urban-vision.parquet      # compare with traffic-road-sign-urban-vision.checksums.json
python traffic-road-sign-urban-vision.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
