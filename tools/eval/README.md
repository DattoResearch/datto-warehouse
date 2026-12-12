# Datto Reference Evaluators (All 26 Packs)

Stdlib + `pyarrow` reference evaluators for verifying downloaded Datto Parquet packs and scoring your own model predictions. No cloud APIs are called and no claimed model benchmarks are bundled — measure your own model directly against the shipped ground truth.

## Quickstart (unified router)

```bash
# List all 26 pack routes
python tools/eval/eval_router.py --list

# Self-check any downloaded pack
python tools/eval/eval_router.py --slug 025-industrial-panel-gauge-reading --self-check pack.parquet --json

# Score your model's JSONL predictions against ground truth
python tools/eval/eval_router.py --slug 025-industrial-panel-gauge-reading --gt pack.parquet --preds preds.jsonl --json
```

## Pack Matrix — New Packs (`020–028`)

| Pack Slug | Task Type | Evaluator | Extra Schema Columns | Expected `preds.jsonl` Fields |
|---|---|---|---|---|
| `020-modal-obstruction-recovery` | `gui_grounding` | `eval_grounding.py` | `bbox_px`, `viewport_w`, `viewport_h`, `element_role`, `is_negative`, `ui_state`, `recovery_action` | `sample_id`, `bbox_1000` or `point_1000` |
| `021-form-validation-error-states` | `gui_grounding` | `eval_grounding.py` | `bbox_px`, `viewport_w`, `viewport_h`, `element_role`, `is_negative`, `ui_state`, `recovery_action` | `sample_id`, `bbox_1000` or `point_1000` |
| `022-cli-error-fix-traces` | `cli_trace_fix` | `eval_cli_traces.py` | `shell_type`, `error_stderr`, `fix_command`, `exit_code_before`, `exit_code_after` | `sample_id`, `fix_command` |
| `023-gui-element-attributes` | `gui_grounding` | `eval_grounding.py` | `bbox_px`, `viewport_w`, `viewport_h`, `element_role`, `is_negative`, `ui_state`, `recovery_action` | `sample_id`, `bbox_1000` or `point_1000` |
| `024-table-to-json-exact` | `table_to_json` | `eval_document_table.py` | `table_cells_json`, `row_count`, `col_count` | `sample_id`, `table_cells` (list of rows) |
| `025-industrial-panel-gauge-reading` | `instrument_reading` | `eval_physical_vision.py` | `physical_domain`, `sensor_reading_value`, `sensor_unit`, `tolerance_pct`, `affordance_points_1000`, `capture_source_license` | `sample_id`, `sensor_reading_value`, `sensor_unit`, optional `bbox_1000` |
| `026-pcb-hardware-defect-grounding` | `pcb_defect_grounding` | `eval_physical_vision.py` | `physical_vision_v1` columns | `sample_id`, `predictions` (empty list for hard negatives) |
| `027-egocentric-affordance-keyframes` | `egocentric_affordance` | `eval_physical_vision.py` | `physical_vision_v1` columns | `sample_id`, `affordance_points_1000` (`[[x, y], ...]`), optional `bbox_1000` |
| `028-retail-shelf-logistics-dense` | `retail_shelf_detection` | `eval_physical_vision.py` | `physical_vision_v1` columns | `sample_id`, `predictions` (`[{"bbox_1000": [...]}]`) |

## Photography Packs (`region_annotations: none`)

Packs `008`, `010`, `013`, `014`, `017`, and `019` are image-classification + VLM captioning packs and intentionally ship **no bounding boxes**. `eval_router.py` reports `region_annotations: none` rather than fabricating box scores.
