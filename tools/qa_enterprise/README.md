# Enterprise QA tools

| file | purpose |
|---|---|
| `cross_pack_dedupe.py` | duplicate preview images / sample IDs / source URLs and cross-split leakage across packs → `data/CROSS_PACK_AUDIT.json` |
| `hard_negative_auditor.py` | streams `is_negative` / `ui_state` / `meta_json` columns from R2 and scores hard-negative coverage → `data/HARD_NEGATIVE_AUDIT.json` |
| `upgrade_quality_reports.py` | enriches every live `QUALITY_REPORT.json` with the v2 scorecard fields |
| `log_erratum.py` | appends/updates `data/erratum.json` and regenerates `ERRATUM_LOG.md` |

```bash
python tools/qa_enterprise/cross_pack_dedupe.py
python tools/qa_enterprise/hard_negative_auditor.py
python tools/qa_enterprise/upgrade_quality_reports.py
python tools/qa_enterprise/log_erratum.py --slug <slug> --status OPEN --summary "report text"
```

`hard_negative_auditor.py` never downloads a pack whole; it uses R2 Range requests
with an 8 MB read-ahead buffer. In tests use `--local-dir` for local Parquet files.
