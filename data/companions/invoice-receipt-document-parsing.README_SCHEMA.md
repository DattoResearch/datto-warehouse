# Invoice & Receipt Document Parsing (Grounded JSON) — schema card

`invoice-receipt-document-parsing` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **6,000** |
| Annotations | **42,000** |
| Size | 206.3 MB |
| Task | `document_parsing` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | MIT (template) |
| SHA-256 | `91736a8e87c7a6b6f9a89dfad44c3b4082cac77ea621dfc32c69b39fa7ff2121` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 600 | 10.0% |
| `train` | 4,800 | 80.0% |
| `val` | 600 | 10.0% |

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
sha256sum invoice-receipt-document-parsing.parquet      # compare with invoice-receipt-document-parsing.checksums.json
python invoice-receipt-document-parsing.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
