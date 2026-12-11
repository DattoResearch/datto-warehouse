# Web UI Grounding Core (Desktop & Mobile) — schema card

`web-ui-grounding-core` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **1,203** |
| Annotations | **33,946** |
| Size | 53.8 MB |
| Task | `gui_grounding` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | CC-BY-4.0 |
| SHA-256 | `d36b60356ca9a4718be4db08c7c55f4781cea35a9c18b05a23ac2e9a8a75e892` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 122 | 10.1% |
| `train` | 959 | 79.7% |
| `val` | 122 | 10.1% |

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

Every annotation carries `bbox_1000`, `point_1000`, `element_modality` and a natural-language `instruction`.

## Verify before you train

```bash
sha256sum web-ui-grounding-core.parquet      # compare with web-ui-grounding-core.checksums.json
python web-ui-grounding-core.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
