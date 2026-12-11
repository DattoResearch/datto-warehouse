# Code Diff & Syntax Highlighting Vision — schema card

`code-diff-syntax-highlighting-vision` · revision **2026-W50** · schema v1.0

| | |
|---|---|
| Rows | **4,500** |
| Annotations | **141,030** |
| Size | 87.2 MB |
| Task | `GUI grounding on code diff / editor / log panels` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | MIT (self-authored snippets) |
| SHA-256 | `95e0bbf9c562a4b4fa69529b0aed27f6de05ff4e15b9176918768b7ab3d653ab` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 450 | 10.0% |
| `train` | 3,600 | 80.0% |
| `val` | 450 | 10.0% |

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
sha256sum code-diff-syntax-highlighting-vision.parquet      # compare with code-diff-syntax-highlighting-vision.checksums.json
python code-diff-syntax-highlighting-vision.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
