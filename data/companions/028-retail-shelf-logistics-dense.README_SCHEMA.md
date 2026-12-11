# Retail Shelf & Logistics Dense Detection — schema card

`028-retail-shelf-logistics-dense` · revision **2026-W50** · schema v2.0

| | |
|---|---|
| Rows | **1,200** |
| Annotations | **72,000** |
| Size | 208.2 MB |
| Task | `retail_shelf_detection` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | CC-BY-4.0 |
| SHA-256 | `961c2efd7ae5880635f0b3b5c3a16f082a1692287f64bf3565fe5fa284a8f4cf` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 105 | 8.8% |
| `train` | 997 | 83.1% |
| `val` | 98 | 8.2% |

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
| `physical_domain` | string | industrial | robotics | logistics | iot |
| `sensor_reading_value` | float | numeric sensor / gauge value |
| `sensor_unit` | string | unit for the reading (bar, °C, mm, …) |
| `tolerance_pct` | float | acceptable tolerance in percent |
| `affordance_points_1000` | string | JSON list of [x,y] interaction points (0-1000) |
| `capture_source_license` | string | license of the capture, when different from the image |

## Region annotations

Every annotation carries `bbox_1000`, `point_1000`, `element_modality` and a natural-language `instruction`.

## Verify before you train

```bash
sha256sum 028-retail-shelf-logistics-dense.parquet      # compare with 028-retail-shelf-logistics-dense.checksums.json
python 028-retail-shelf-logistics-dense.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
