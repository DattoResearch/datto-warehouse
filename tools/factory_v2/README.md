# Universal Zero-Disk Factory v2

Production data factory for **Digital AI** and **Physical AI** packs. One core
schema, three additive profiles, five hard QA gates, and a packer that streams
8 MB at a time.

```
tools/factory_v2/
├── schema_contract.py   core 17 columns + digital_gui_v2 / digital_cli_trace_v1 / physical_vision_v1
├── qa_gate.py           5 gates + QUALITY_REPORT.json + LICENSE_AUDIT.csv
├── stream_packer.py     JSONL/Parquet -> zstd Parquet -> SHA-256 -> R2 (multipart 8 MB)
└── README.md
```

## Core contract (17 columns, byte-compatible with the live packs)

`sample_id`, `dataset_slug`, `source_url`, `license`, `attribution`, `kind`,
`image_webp`, `width`, `height`, `image_sha256`, `annotation_count`,
`annotations_json`, `caption`, `task`, `meta_json`, `split`,
`vlm_messages_json`.

Coordinates are always `0–1000`, origin top-left. `split` is `train | val | test`.

## Additive profiles

| profile | extra columns |
|---|---|
| `digital_gui_v2` | `bbox_px`, `viewport_w`, `viewport_h`, `element_role`, `is_negative`, `ui_state`, `recovery_action` |
| `digital_cli_trace_v1` | `shell_type`, `error_stderr`, `fix_command`, `exit_code_before`, `exit_code_after` |
| `physical_vision_v1` | `physical_domain`, `sensor_reading_value`, `sensor_unit`, `tolerance_pct`, `affordance_points_1000`, `capture_source_license` |

Profiles are additive only: a pack is `core` **or** `core + one profile`.

## Five QA gates

1. **Schema & type integrity** — every core/profile column, Arrow types, no fully-null content column, rows > 0.
2. **Coordinate & geometry** — every `bbox_1000` / `point_1000` in `[0, 1000]`, `x1 ≤ x2`, `y1 ≤ y2`, point inside its box, `bbox_px` non-negative, affordance points valid.
3. **Dedupe & split leakage** — exact SHA-256 and 64-bit dHash; identical or near-duplicate (Hamming ≤ 5) images leaking between `train` and `val`/`test` hard-fail, as does a `source_url` group in two splits.
4. **Commercial license allowlist** — `CC0-1.0`, `Public Domain`, `CC-BY-4.0`, `CC-BY-3.0`, `MIT`, `Apache-2.0`, `BSD-3-Clause`, `Datto-Original-Capture`. `-NC`, `-ND`, `GPL`, `Unknown`, empty → hard fail.
5. **Artifacts** — writes `QUALITY_REPORT.json` and `LICENSE_AUDIT.csv` next to the pack.

Run it directly:

```bash
python tools/factory_v2/qa_gate.py --parquet pack.parquet --slug my-pack \
    --profile digital_gui_v2 --out ./qa
```

## Pack from JSONL (dry-run by default)

```bash
python tools/factory_v2/stream_packer.py \
    --input records.jsonl --slug my-pack --profile digital_gui_v2 \
    --out ./build --dry-run
```

`records.jsonl` fields: `sample_id`, `source_url`, `license`, `attribution`,
`kind`, `image_file` (relative to the JSONL) or `image_b64`, `caption`, `task`,
`annotations` (`bbox_1000`, `point_1000`, `instruction`), `meta`, `split`
(optional; deterministic 80/10/10 by `source_url` when absent), plus any
profile columns at the top level or inside `meta`.

Dry-run writes the Parquet to a `TemporaryDirectory`, runs all five gates, prints
the SHA-256, and deletes the Parquet. Use `--keep-parquet PATH` only when you
explicitly want a local copy.

## Upload (still zero-disk)

```bash
python tools/factory_v2/stream_packer.py --input records.jsonl --slug my-pack \
    --profile physical_vision_v1 --upload --bucket datto-datasets
```

* Refuses a zero-row pack (`--min-rows`, default 1).
* Refuses to overwrite an existing `<slug>.parquet` unless `--allow-overwrite`.
* Multipart upload in 8 MB parts; SHA-256 is computed in the same read pass.
* Verifies the R2 `ContentLength` equals the local byte count.
* Uploads `QUALITY_REPORT.json`, `LICENSE_AUDIT.csv`, `<slug>.manifest.json`.
* Calls `tools/build_companions.py --only <slug>`; a missing product folder is
  created with a minimal `config.json`/`state.json` so companions can run.

Credentials come from the environment first, then `important.env` through
`tools/infra_sync.py` (`R2_ENDPOINT`, `R2_ACCESS_KEY_ID`,
`R2_SECRET_ACCESS_KEY`, optional `R2_BUCKET_NAME`).

> **Bucket check:** the credentials currently in `Important.env` can see only
> the `noriresearch` bucket, not `datto-datasets`. Set `--bucket` /
> `R2_BUCKET_NAME` deliberately and never assume the default is the production
> bucket. `infra_sync.py --check` prints the visible bucket names.

## Tests

```bash
/path/to/datto-factory/.venv/bin/python -m unittest tests.test_factory_v2 -v
```

Covers clean `digital_gui_v2` and `physical_vision_v1` packs, bbox/point
failures, exact and perceptual split leakage, `CC-BY-NC` / `Unknown` / empty
licenses, artifact generation, dry-run packing, `min_rows` refusal, and
Parquet-input re-checks.
