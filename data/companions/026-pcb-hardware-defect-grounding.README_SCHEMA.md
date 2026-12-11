# PCB Hardware Defect Grounding — schema card

`026-pcb-hardware-defect-grounding` · revision **2026-W50** · schema v2.0

| | |
|---|---|
| Rows | **1,200** |
| Annotations | **5,300** |
| Size | 108.9 MB |
| Task | `pcb_defect_grounding` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | CC-BY-4.0 + Datto-Original-Capture |
| SHA-256 | `5fa4cb47132a75f332e13c39a811477a35a6eec58fb553645dfc972e840e8ee0` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 291 | 24.2% |
| `train` | 723 | 60.2% |
| `val` | 186 | 15.5% |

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
sha256sum 026-pcb-hardware-defect-grounding.parquet      # compare with 026-pcb-hardware-defect-grounding.checksums.json
python 026-pcb-hardware-defect-grounding.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
