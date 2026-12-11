# Chart & Plot Visual QA Core (Grounded Tables) — schema card

`chart-plot-visual-qa-core` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **10,000** |
| Annotations | **33,335** |
| Size | 133.8 MB |
| Task | `chart_qa` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | BSD-3-Clause repo / public data |
| SHA-256 | `38721f82c0bde13783088a3013005bd16faf01d29186f5287f1d11d8e03553c4` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 1,020 | 10.2% |
| `train` | 7,960 | 79.6% |
| `val` | 1,020 | 10.2% |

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
sha256sum chart-plot-visual-qa-core.parquet      # compare with chart-plot-visual-qa-core.checksums.json
python chart-plot-visual-qa-core.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
