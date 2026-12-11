# Table to JSON Exact (Cells, Text & Coordinates) — schema card

`024-table-to-json-exact` · revision **2026-W50** · schema v2.0

| | |
|---|---|
| Rows | **1,000** |
| Annotations | **29,200** |
| Size | 42.7 MB |
| Task | `table_to_json` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | Datto-Original-Capture |
| SHA-256 | `7dd62891f071f299f20f93a3507a4f8134472e944d27c412f9e825d5d006ef97` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 100 | 10.0% |
| `train` | 800 | 80.0% |
| `val` | 100 | 10.0% |

## Columns

| column | type | meaning |
|---|---|---|
| `sample_id` | string | stable unique row id |
| `dataset_slug` | string | pack slug this row belongs to |
| `source_url` | string | public origin of the page / image / render |
| `license` | string | source license (CC0 / PD / CC-BY / MIT / …) |
| `attribution` | string | attribution text kept from the source |
| `kind` | string | `ui` | `image` | `doc` | `text` |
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
| `table_cells_json` | string | JSON list of {r,c,text,bbox_1000} for each cell |
| `row_count` | int32 | number of table rows |
| `col_count` | int32 | number of table columns |

## Region annotations

Every annotation carries `bbox_1000`, `point_1000`, `element_modality` and a natural-language `instruction`.

## Verify before you train

```bash
sha256sum 024-table-to-json-exact.parquet      # compare with 024-table-to-json-exact.checksums.json
python 024-table-to-json-exact.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
