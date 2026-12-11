# CLI Error → Fix Traces (Verified Exit Codes) — schema card

`022-cli-error-fix-traces` · revision **2026-W50** · schema v2.0

| | |
|---|---|
| Rows | **1,560** |
| Annotations | **0** |
| Size | 36.5 MB |
| Task | `cli_trace_fix` |
| Coordinate system | n/a (text trace) |
| License | Datto-Original-Capture |
| SHA-256 | `1466f24ec740ca6e98a8c4d2fec95b4ccb2b1402acac007cf04d016061e7316e` |

## Splits (group-safe, deterministic)

| split | rows | share |
|---|---|---|
| `test` | 173 | 11.1% |
| `train` | 1,231 | 78.9% |
| `val` | 156 | 10.0% |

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
| `shell_type` | string | bash | zsh | powershell | cmd |
| `error_stderr` | string | captured stderr for the failing command |
| `fix_command` | string | command that resolves the failure |
| `exit_code_before` | int32 | exit code before the fix |
| `exit_code_after` | int32 | exit code after the fix |

## Region annotations

This pack ships **no bounding boxes**: the source provides no region ground truth, so none is invented. `meta_json.region_annotations = "none"`. Use it for classification + captioning.

## Verify before you train

```bash
sha256sum 022-cli-error-fix-traces.parquet      # compare with 022-cli-error-fix-traces.checksums.json
python 022-cli-error-fix-traces.load_sample.py
```

If a row looks wrong, report it with the `sample_id` — fixes are recorded in `CHANGELOG.md`
under a new `revision`, and the pack is re-issued with a new SHA-256.
