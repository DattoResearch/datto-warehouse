# Retail Shelf & Packaging Imagery (OCR-ready, CC0/CC-BY) — schema card

`retail-shelf-packaging-ocr` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **299** |
| Annotations | **0** |
| Size | 31.6 MB |
| Task | `image_classification + vlm_captioning` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | CC0 / Public Domain / CC-BY |
| SHA-256 | `c0381f3a3a458b2cb05d46c12ffcb3f6144850578d499daa686a07751731dabf` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 29 | 9.7% |
| `train` | 241 | 80.6% |
| `val` | 29 | 9.7% |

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
sha256sum retail-shelf-packaging-ocr.parquet      # compare with retail-shelf-packaging-ocr.checksums.json
python retail-shelf-packaging-ocr.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
