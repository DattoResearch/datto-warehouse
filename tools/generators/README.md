# Phase 2 generators

Deterministic, local-only producers for the five digital mini-packs. No source
image is downloaded; every fixture is rendered from HTML we own, so the license
is `Datto-Original-Capture`.

| pack | module | rows | method |
|---|---|---|---|
| 020-modal-obstruction-recovery | `gui_modals.py` | 800–1,200 | blocked/recovered pairs, cookie/modal/newsletter/age/interstitial/toast |
| 021-form-validation-error-states | `forms.py` | 1,000+ | multi-step forms with inline errors and disabled submit |
| 022-cli-error-fix-traces | `cli_traces.py` | 1,500 | commands executed in a temp dir; before ≠ 0, after = 0 |
| 023-gui-element-attributes | `gui_attributes.py` | 1,200+ | role/ARIA/text/bbox per element across dashboards/settings/tables |
| 024-table-to-json-exact | `tables.py` | 1,000 | rendered tables with DOM cell ground truth in `table_cells_json` |

## Build

```bash
# dry-run (default): QA only, no R2/HF writes
python tools/generators/build_pack.py --pack 020 --dry-run

# publish one pack: HF sample -> R2 -> product metadata -> companions
python tools/generators/build_pack.py --pack 020 --publish

# batches
python tools/generators/build_pack.py --batch 2a --publish
python tools/generators/build_pack.py --batch 2b --publish

# after all five are live, update the 22-item catalog + catalog.js
python tools/generators/finalize.py
```

`publish.py` uses the factory's proven R2 credentials (`datto-factory/.env`) and
the `datto-datasets` bucket. The newer `Important.env` R2 keys only see the
`noriresearch` bucket; do not point the publisher at them.

## Rules

* Every pack must pass `tools/factory_v2/qa_gate.py` 5/5 before upload.
* UI/document captures use `kind="ui"`/`"doc"`; perceptual dHash leakage is
  enforced for photographic packs (`kind="image"`), where near-duplicates are a
  real risk. Exact SHA-256 and source-group leakage are enforced for every kind.
* `is_negative=True` on 020 means the primary action is covered by the overlay
  (real `elementFromPoint` hit test), not merely styled as disabled.
* 022 rows are only emitted after the failing command returns non-zero and the
  fix returns 0 in an isolated temporary directory.
