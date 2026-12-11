# Datto reference evaluators

1. `python tools/eval/eval_grounding.py --self-check pack.parquet` (or `--gt pack.parquet --preds preds.jsonl`) for GUI / Physical packs.
2. `python tools/eval/eval_document_table.py --self-check pack.parquet` (or `--gt ... --preds ...`) for table-to-JSON packs.
3. `python tools/eval/eval_cli_traces.py --self-check pack.parquet` (or `--gt ... --preds ...`) for CLI error/fix traces.
