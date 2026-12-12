# MASTER_PROGRESS — Datto Data Warehouse

Central status file for the multi-phase build. Updated whenever a part of a phase
finishes. Test counts are copied from real runs, never estimated.

Repository: `/home/reganda-ro-valdora/Project Cashflow 2/Web Design/datto-warehouse`
Live site: https://datto-warehouse.pages.dev

## Phase board

| phase | scope | status |
|---|---|---|
| 0 | Production baseline: 17 packs, R2, PayPal/Solana checkout, security hardening, companions, CLI v1 | **DONE** (pre-existing) |
| 1 | Scale-ready foundation: `important.env` infra, Brevo receipts, PayPal env guard, CLI v2, factory v2, cloud workers, QA suites | **DONE** (with credential blockers below) |
| 2 | Mass production Digital mini-packs 020–024 | **DONE** — 5/5 published to R2 + HF, catalog 22 |
| 3 | Physical AI packs 025–028 (industrial gauge, PCB defects, egocentric affordance, retail shelf) | **DONE** — 4/4 published to R2 + HF, catalog 26 |
| 4 | Enterprise QA: benchmark evals, cross-pack dedupe, hard-negative audit, QUALITY_REPORT v2, ERRATUM log | **DONE** |
| 5 | Catalog architecture: 4 vertical tracks, domain bundles, live telemetry, backend sync | **DONE** — 26 live packs, 4 bundles, telemetry PASS |
| 6 | UI/UX Redesign V2 + Lane C (the only phase allowed to touch legacy HTML/CSS) | **PARTIAL** — telemetry/erratum wiring, CLI surfaces (Docs + Checkout Step 3), copy hygiene DONE 2026-12-12; visual V2 application pending owner asset review (see `MASTER_HANDOFF_REPORT.md` §2/§6) |
| 7 | Buyer docs / eval starters for every new pack | **DONE (evidence)** — uniform 26-pack `tools/eval/eval_router.py` + `test_phase7_eval_starters.py` 3/3 green 2026-12-12; board TODO was stale |
| 8 | Scale QA sweep + revision bump | **DONE** — CROSS_PACK_AUDIT PASS, audit_zero_disk 26/26 |
| 9 | Final security re-audit and load test | **PARTIAL** — offline suites + live redteam green 2026-12-12 (redteam 9/9, v5 34/34, v4 19/19, brevo 12/12, CLI 31, factory-v2 17, enterprise 9, phase7 3, audit 26/26, probe median 67 ms); formal signed report + concurrency load test pending |
| 10 | Launch / handoff | **PARTIAL** — `MASTER_HANDOFF_REPORT.md` written 2026-12-12, board synced; polish commit `d1f5bd7` **pushed + deployed + live-gated** (Gelombang 1: qa_live 70 pages problems=0, redteam `--live` 11/11, deployment `964cce12`); real-money smoke tests + Brevo sender still need owner approval |

## Phase 1 checklist

### A — Credentials, infra, email, PayPal guard
- [x] `.gitignore` covers `.env`, `*.env`, `important.env`, `Important.env`, `IMPORTANT.txt`.
- [x] `tools/infra_sync.py` parses both dotenv and the human-formatted notes file; prints **names/status only**.
- [x] `--check` verifies Cloudflare token (user + account endpoint), Pages project, R2 credentials, PayPal sandbox OAuth, Brevo account, sender presence.
- [x] `--sync-secrets --env preview|production [--dry-run]` builds a Pages `deployment_configs` PATCH and reads keys back without values.
- [x] `functions/_lib/email_brevo.js`: order receipt + ticket confirmation, best-effort, never throws, never logs secrets.
- [x] Receipt wired into PayPal capture, Stripe verify and `request-dataset` via `ctx.waitUntil`.
- [x] `_lib/paypal.js` uses `PAYPAL_ENV` (authoritative) with `PAYPAL_MODE` fallback; `payment-config` exposes both.
- [x] `tools/test_brevo_email.py`: status by default, sends only with `--send-to`.

### B — CLI `datto-data`
- [x] `datto_data/config.py` (base URL, 8 MB chunk, env names, retry policy, exit codes, domain map).
- [x] `client.py`: stdlib urllib, retry/backoff on 408/429/5xx, streaming SHA-256, `<slug>.parquet.part` + atomic rename.
- [x] `list --json --task --domain`, `info --json` (3 suggestions, exit 2), `pull`, `validate --strict`, `verify-hash`.
- [x] `validate`: 17 columns, types, all-null columns, bbox/point 0–1000 with `x1 ≤ x2`, split values, annotation count; friendly pyarrow hint.
- [x] `pyproject.toml` extras `[validate] = pyarrow>=14.0.0 + pandas>=2.0.0`.
- [x] README + QUICKSTART snippets updated (pip, pull, pandas, HF `datasets`).

### C — Universal Zero-Disk Factory v2
- [x] `schema_contract.py`: core 17 + `digital_gui_v2`, `digital_cli_trace_v1`, `physical_vision_v1`; `validate_dataframe_against_profile`.
- [x] `qa_gate.py`: 5 gates, dHash 64-bit, split leakage (exact + perceptual + source_url group), strict license allowlist, artifacts.
- [x] `stream_packer.py`: zstd Parquet, 8 MB multipart R2, SHA-256 in the same pass, dry-run default, overwrite guard, ContentLength check, companion trigger.
- [x] `README.md` documents the contract, gates, commands and the bucket hazard.

### D — Cloud offload workers
- [x] `tools/cloud_workers/colab_kaggle_worker.py`: Colab/Kaggle secrets, licensed source filter, in-memory WebP, shard Parquet, QA, R2 upload, `--final` guard.
- [x] `tools/cloud_workers/README.md`: notebook steps, job JSON, shard merge policy.

### E — Tests and tracking
- [x] `tests/test_cli_datto_data.py` (28 tests, local mock HTTP).
- [x] `tests/test_factory_v2.py` (17 tests).
- [x] `tests/test_brevo_email.mjs` (11 tests, mock fetch).
- [x] `tools/update_master_progress.py` for the verification snapshot.
- [x] Existing suites re-run (security, v5, v4, zero-disk audit).

## Phase 2 checklist — Digital mini-packs 020–024

### Batch 2A
- [x] `020-modal-obstruction-recovery` — 900 rows, 2,259 annotations, 24 columns, `digital_gui_v2`, 50% `is_negative=True` before-state rows.
- [x] `021-form-validation-error-states` — 1,102 rows, 4,408 annotations, 24 columns, `digital_gui_v2`, inline errors + disabled submit.
- [x] `022-cli-error-fix-traces` — 1,560 rows, verified `exit_code_before != 0` and `exit_code_after == 0`, `digital_cli_trace_v1`, 22 columns.

### Batch 2B
- [x] `023-gui-element-attributes` — 1,200 rows, 4,800 annotations, 24 columns, role/ARIA/text/bbox per element.
- [x] `024-table-to-json-exact` — 1,000 rows, 29,200 cell annotations, `document_table_v1`, DOM-exact `table_cells_json`.

### Pipeline
- [x] All five packs pass 5/5 QA gates (`QUALITY_REPORT.json` in each `products/<slug>/dist/`).
- [x] Parquet + QA report + license audit + manifest uploaded to `datto-datasets`.
- [x] HF sample repos `DattoResearch/<slug>-sample` created (100 rows each, HTTP 200).
- [x] `tools/build_companions.py` rebuilt all 22 packs (built=22, failed=0, revision 2026-W50).
- [x] `data/datasets.json` + `functions/_lib/catalog.js` now list 22 packs; bundle stays `$199`.
- [x] Pages deployed; live `datasets.json` has 22 entries; CLI `datto list` shows 22.
- [x] `datto validate` PASS on all five public 100-row samples.
- [x] `qa_live.py`: 62 pages, problems=0; checkout live probe OK.

### Phase 2 pack totals

| pack | rows | annotations | splits (train/val/test) | SHA-256 (16) |
|---|---:|---:|---|---|
| 020-modal-obstruction-recovery | 900 | 2,259 | 714 / 108 / 78 | `55790d5a77b9aff7` |
| 021-form-validation-error-states | 1,102 | 4,408 | 912 / 89 / 101 | `be0a1f6a70de8c2c` |
| 022-cli-error-fix-traces | 1,560 | 0 | 1231 / 156 / 173 | `1466f24ec740ca6e` |
| 023-gui-element-attributes | 1,200 | 4,800 | 960 / 120 / 120 | `e651dd7b4286ff56` |
| 024-table-to-json-exact | 1,000 | 29,200 | 800 / 100 / 100 | `7dd62891f071f299` |
| **total** | **5,762** | **40,667** | | |

Catalog now: **22 packs · 53,537 rows · 550,473 annotations**.

> Upload note: the R2 keys in `Important.env` only see the `noriresearch` bucket, so the
> publisher used the proven `datto-factory/.env` keys for `datto-datasets`. Pages deploy
> used the existing Wrangler OAuth session (the account that owns `datto-warehouse`), not
> the account-scoped token from `Important.env`. Prices of the 17 legacy packs and the
> `$199` bundle are unchanged.

## Phase 3 checklist — Physical AI packs 025–028

### Batch 3A
- [x] `025-industrial-panel-gauge-reading` — 1,464 rows / 4,259 annotations, Apache-2.0 synthetic simulator gauges, 266 glare/off hard negatives (18.2%).
- [x] `026-pcb-hardware-defect-grounding` — 1,200 rows / 5,300 annotations, 1,020 CC-BY-4.0 defect tiles + 180 clean-board hard negatives (15%).

### Batch 3B
- [x] `027-egocentric-affordance-keyframes` — 1,200 rows / 1,788 hand boxes, Apache-2.0 real factory egocentric frames, MediaPipe hand pre-labels.
- [x] `028-retail-shelf-logistics-dense` — 1,200 rows / 72,000 boxes, CC-BY-4.0 real Polish store shelves, dense SKU detection.

### Pipeline and guards
- [x] `tools/generators/physical/` with `gauge.py`, `pcb.py`, `egocentric.py`, `shelf.py`, `SOURCES_AUDIT.md`.
- [x] Per-row `source_url` + `capture_source_license`; `LICENSE_AUDIT.csv` now has one line per sample.
- [x] Union-find perceptual clustering for PCB tiles and shelf shots; no near-duplicate split leakage.
- [x] Zero-disk: source images streamed one at a time; 027 reads Parquet by HTTP range; 028 streams the 223 MB annotation index to temp and deletes it.
- [x] `physical_offload.py` is the ready Colab/Kaggle runner; local streaming was used for this run.
- [x] Companions rebuilt **26/26**, catalog `data/datasets.json` + `catalog.js` **26 packs**, bundle stays **$199**.

### Phase 3 pack totals

| pack | rows | annotations | splits (train/val/test) | SHA-256 (16) |
|---|---:|---:|---|---|
| 025-industrial-panel-gauge-reading | 1,464 | 4,259 | 1213 / 110 / 141 | `3aba7fe8aea52f1c` |
| 026-pcb-hardware-defect-grounding | 1,200 | 5,300 | 723 / 186 / 291 | `5fa4cb47132a75f3` |
| 027-egocentric-affordance-keyframes | 1,200 | 1,788 | 960 / 130 / 110 | `79849901d7db45fd` |
| 028-retail-shelf-logistics-dense | 1,200 | 72,000 | 997 / 98 / 105 | `961c2efd7ae58806` |
| **total** | **5,064** | **83,347** | | |

Catalog now: **26 packs · 58,601 rows · 633,820 annotations**.

## Phase 4 checklist — Enterprise QA

- [x] `tools/eval/eval_grounding.py` — Point-in-BBox, IoU@0.5/0.75, 0–1000 sanity, `--self-check` and `--gt/--preds`.
- [x] `tools/eval/eval_document_table.py` — cell JSON, row/col consistency, exact cell/table match.
- [x] `tools/eval/eval_cli_traces.py` — exit-code contract, dangerous-command scan, exact fix match.
- [x] `tools/eval/README.md` — 3-line buyer/internal quickstart.
- [x] `tools/qa_enterprise/cross_pack_dedupe.py` — 26 packs, 520 preview rows, **PASS**, 0 overlap.
- [x] `tools/qa_enterprise/hard_negative_auditor.py` — streams `is_negative`/`ui_state`/`meta_json` from R2 with 8 MB read-ahead.
- [x] `tools/qa_enterprise/upgrade_quality_reports.py` — **26/26** reports now `schema_version: "2.0"` with gates summary, split distribution, hard-negative ratio, coordinate contract, license status, evaluator mapping.
- [x] `ERRATUM_LOG.md` + `data/erratum.json` + `tools/qa_enterprise/log_erratum.py`; empty log is honest (no buyer reports yet).
- [x] `tests/test_enterprise_qa.py` — **8/8 PASS**.

## Files added in Phase 2

```
tools/generators/{__init__,common,build_pack,publish,finalize}.py
tools/generators/{gui_modals,forms,cli_traces,gui_attributes,tables}.py
tools/generators/README.md
tools/factory_v2/schema_contract.py              (+ document_table_v1)
tools/factory_v2/qa_gate.py                      (kind-aware perceptual gate)
tools/factory_v2/stream_packer.py                (+ iterable input, table_cells_json)
tools/build_companions.py                        (profile columns / task type)
data/companions/02*.{manifest.json,checksums.json,README_SCHEMA.md,load_sample.py}
data/preview_rows/02*.json
assets/previews/02*-preview.webp
data/datasets.json                               (22 entries)
data/companions_index.json                       (22 entries)
functions/_lib/catalog.js                        (regenerated, $199 bundle unchanged)
CHANGELOG.md                                     (2026-W50, 22 packs)
```

## Files added in Phase 1

```
cli/datto-data/datto_data/config.py
cli/datto-data/datto_data/{client,validator,cli}.py      (rewritten)
cli/datto-data/{README.md,QUICKSTART_SNIPPETS.md,pyproject.toml}
functions/_lib/email_brevo.js
functions/_lib/paypal.js                                  (env guard)
functions/api/payment-config.js                           (paypal_env)
functions/api/paypal/capture-order.js                     (receipt hook)
functions/api/stripe/verify-session.js                    (receipt hook)
functions/api/request-dataset.js                          (ticket hook)
tools/infra_sync.py
tools/test_brevo_email.py
tools/factory_v2/{__init__,schema_contract,qa_gate,stream_packer}.py
tools/factory_v2/README.md
tools/cloud_workers/colab_kaggle_worker.py
tools/cloud_workers/README.md
tools/update_master_progress.py
tests/test_cli_datto_data.py                              (expanded)
tests/test_factory_v2.py
tests/test_brevo_email.mjs
MASTER_PROGRESS.md
```

`functions/_lib/catalog.js`, `functions/_middleware.js`, `_headers`, prices and the
legacy HTML/CSS were **not** modified.

## Verification snapshot

<!-- VERIFICATION_SNAPSHOT_START -->
### Latest verification snapshot — 2026-12-11T11:39:29+00:00

Commit: `f443c42`

| suite | passed | failed | status |
|---|---:|---:|---|
| `test_enterprise_qa.py` | 9 | 0 | PASS |
| `test_factory_v2.py` | 17 | 0 | PASS |
| `test_cli_datto_data.py` | 31 | 0 | PASS |
| `test_security_redteam.mjs (local + live)` | 9 | 0 | PASS |
| `test_v5_payments.mjs` | 34 | 0 | PASS |
| `test_v4_suite.mjs` | 19 | 0 | PASS |
| `test_brevo_email.mjs` | 12 | 0 | PASS |
| `audit_zero_disk.py (datasets)` | 26 | 0 | PASS |
| `eval self-check (7 samples)` | 7 | 0 | PASS |

CROSS_PACK_AUDIT.json: PASS, 26 packs / 520 preview rows / 0 overlap. HARD_NEGATIVE_AUDIT.json: WARN, 24 applicable packs, 20 need more negatives next cycle; 025/026 pass (18.2%/15%). QUALITY_REPORT v2: 26/26. qa_live.py: 70 pages, problems=0; checkout PayPal live HTTP 200. datto list --domain physical: 9 packs (4 new).
<!-- VERIFICATION_SNAPSHOT_END -->

## Phase 5 — Catalog architecture, vertical bundling & backend sync

- [x] `data/datasets.json` and `functions/_lib/catalog.js` now carry `vertical` on all 26 live packs: **digital-agents 7 · code-cli 3 · document-ai 7 · physical-ai 9**.
- [x] Four server-side bundles: `all-access-pass` **$199** (26 packs), `bundle-digital-agents` **$129** (10 packs), `bundle-physical-ai` **$129** (9 packs), `bundle-document-ai` **$119** (7 packs). Prices are never read from the client.
- [x] `includedSlugs()` / `isBundle()` / `isPurchasable()` added to the generated catalog module; `all-access-vault` is an alias of `all-access-pass`.
- [x] PayPal create/capture, Solana verify, Stripe create/verify and `/api/download` resolve bundle grants: every `included_slugs` entry is downloadable; a grant for bundle A is rejected **403** for a slug outside A.
- [x] `/api/download` returns a one-grant bundle manifest; bundle slugs themselves are not downloadable files.
- [x] Brevo Order Receipt / Instant Unlock lists every unlocked slug and the relevant `datto pull` commands for bundles.
- [x] `tools/sync_catalog_telemetry.py` generates `data/telemetry_live.json` from datasets + companions + CROSS_PACK_AUDIT + erratum + CHANGELOG; fails when a live catalog slug is missing from `datasets.json` or `companions_index.json`.
- [x] CLI: `datto list --vertical`, `datto bundles [--json]`, `datto pull --bundle <slug>` (streaming 8 MB, per-file SHA-256, safe skip when a local file already matches).
- [x] Tests: `test_v5_payments.mjs` 34, `test_brevo_email.mjs` 12, `test_cli_datto_data.py` 31, `test_enterprise_qa.py` 9. No legacy HTML/CSS touched.
- [x] Deployed to Cloudflare Pages (`datto-warehouse`, branch `main`) from commit `ff87279`; live telemetry and catalog return HTTP 200 with 26 live packs and 4 bundles.

### Live telemetry snapshot (`data/telemetry_live.json`)

| metric | value |
|---|---|
| live datasets | **26** |
| total rows | **58,601** |
| total annotations | **633,820** |
| total size | **2.81 GB** |
| latest revision | **2026-W50** |
| unit catalog value | **$1,744** ($29.76 / 1k rows · $2.75 / 1k annotations) |
| All-Access Vault | **$199** · **$1,545 savings** vs unit catalog |
| bundle savings | digital-agents **$491** · physical-ai **$492** · document-ai **$384** |
| QA | CROSS_PACK_AUDIT **PASS** · 26 packs · 0 overlaps · 0 open erratum · R2 streaming operational |

### Ready for Phase 6 (UI/UX Redesign V2 + Lane C)?

Yes at the data/API layer: `data/telemetry_live.json` is the only number source the Landing/Catalog/Pulse pages need, bundle prices and grant scopes are server-enforced, and the legacy pages are untouched. The catalog backend is deployed; Phase 6 can rebuild the HTML/CSS against the telemetry JSON.

## Credential blockers found during Phase 1 (must be resolved by the owner)

1. **Pages project mismatch.** The Cloudflare token in `Important.env` is valid and
   account-scoped, but that account owns `tariffledger` and `noriresearch-web`, not
   `datto-warehouse`. `--sync-secrets` is implemented and dry-run tested; the real PATCH
   would 404. A Pages-scoped token for the account that owns `datto-warehouse` is required.
2. **R2 bucket mismatch.** The R2 credentials see only the `noriresearch` bucket, not
   `datto-datasets`. `infra_sync.py --check` prints this warning. Factory uploads must pass
   `--bucket` explicitly and must not assume the production bucket.
3. **Brevo sender missing.** `BREVO_API_KEY` and `BREVO_SMTP_KEY` are present, but
   `BREVO_FROM_EMAIL` is not in the notes file. Receipts stay disabled (by design) until a
   verified sender is added and synced.
4. **PayPal live pair** is present but only the sandbox OAuth check was run, per the phase
   spec. Verify the live pair before switching `PAYPAL_ENV=live` in production.

## Ready for Phase 3?

- Code path: **yes** — five packs are live, companions 22/22, catalog 22, sample validation 5/5.
- Credential caveat: production R2 still uses `datto-factory/.env`; the newer
  `Important.env` R2 keys remain scoped to `noriresearch`. Do not repoint the factory
  until the bucket/account decision is made.
- Recommended Phase 3 action: add the Physical AI mini-packs using the same
  `tools/generators/` + `tools/factory_v2/` pipeline, with `physical_vision_v1`.
