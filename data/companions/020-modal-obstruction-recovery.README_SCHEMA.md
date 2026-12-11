# Modal Obstruction & Recovery (Cookie / Dialog / Popup) — schema card

`020-modal-obstruction-recovery` · revision **2026-W50** · schema v2.0

| | |
|---|---|
| Rows | **900** |
| Annotations | **2,259** |
| Size | 25.9 MB |
| Task | `gui_grounding` |
| Coordinate system | 0-1000 normalized, origin top-left |
| License | Datto-Original-Capture |
| SHA-256 | `55790d5a77b9aff7ab164d030ef50ddc955dead21f26478e248df511bbe27c73` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 78 | 8.7% |
| `train` | 714 | 79.3% |
| `val` | 108 | 12.0% |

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
| `bbox_px` | string | JSON list [x1,y1,x2,y2] in native pixels |
| `viewport_w` | int32 | viewport width used for the capture |
| `viewport_h` | int32 | viewport height used for the capture |
| `element_role` | string | ARIA/UI role of the target element |
| `is_negative` | bool | true when the row shows a state with no valid target |
| `ui_state` | string | default | modal-open | error | disabled |
| `recovery_action` | string | natural-language recovery step for error/disabled states |

## Region annotations

Every annotation carries `bbox_1000`, `point_1000`, `element_modality` and a natural-language `instruction`.

## Verify before you train

```bash
sha256sum 020-modal-obstruction-recovery.parquet      # compare with 020-modal-obstruction-recovery.checksums.json
python 020-modal-obstruction-recovery.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
