# Scientific Diagrams & Flowchart Parsing — schema card

`scientific-diagram-flowchart-parsing` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **5,040** |
| Annotations | **47,040** |
| Size | 77.4 MB |
| Task | `diagram/flowchart structure parsing` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | MIT (synthetic diagrams) |
| SHA-256 | `7f2b2f54ff8aa422b3bb3519f560fb47f8558415391fd1b77f39295f0897b2fb` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 504 | 10.0% |
| `train` | 4,032 | 80.0% |
| `val` | 504 | 10.0% |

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
sha256sum scientific-diagram-flowchart-parsing.parquet      # compare with scientific-diagram-flowchart-parsing.checksums.json
python scientific-diagram-flowchart-parsing.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
