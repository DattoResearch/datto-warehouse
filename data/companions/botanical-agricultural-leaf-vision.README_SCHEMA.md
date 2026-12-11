# Botanical & Agricultural Leaf Vision (CC0/CC-BY) — schema card

`botanical-agricultural-leaf-vision` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **738** |
| Annotations | **0** |
| Size | 33.5 MB |
| Task | `image_classification + vlm_captioning` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | CC0-1.0 / CC-BY-4.0 |
| SHA-256 | `d7f189fa23886dfe712cb053c217c3aa717f8e47cc1561cec832fe801df34a14` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 74 | 10.0% |
| `train` | 590 | 79.9% |
| `val` | 74 | 10.0% |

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
sha256sum botanical-agricultural-leaf-vision.parquet      # compare with botanical-agricultural-leaf-vision.checksums.json
python botanical-agricultural-leaf-vision.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
