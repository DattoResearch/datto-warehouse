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
| 2 | Mass production Digital mini-packs 020–024 | **BLOCKED** on R2 bucket decision + Pages token |
| 3 | Physical AI mini-packs (shelf / gauge / logistics) | TODO |
| 4 | UI/UX Redesign V2 (the only phase allowed to touch legacy HTML/CSS) | TODO |
| 5 | Catalog + pricing refresh for the new packs | TODO |
| 6 | Buyer docs / eval starters for every new pack | TODO |
| 7 | Scale QA sweep + revision bump | TODO |
| 8 | Final security re-audit and load test | TODO |
| 9 | Launch / handoff | TODO |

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
### Latest verification snapshot — 2026-12-11T07:15:57+00:00

Commit: `408ac05`

| suite | passed | failed | status |
|---|---:|---:|---|
| `test_cli_datto_data.py` | 28 | 0 | PASS |
| `test_factory_v2.py` | 17 | 0 | PASS |
| `test_brevo_email.mjs` | 11 | 0 | PASS |
| `test_security_redteam.mjs` | 9 | 0 | PASS |
| `test_v5_payments.mjs` | 30 | 0 | PASS |
| `test_v4_suite.mjs` | 19 | 0 | PASS |
| `audit_zero_disk.py (datasets)` | 17 | 0 | PASS |

infra_sync --check: READY. Warnings: Pages project `datto-warehouse` not visible in the token account; R2 sees only `noriresearch`; BREVO_FROM_EMAIL unset. See blockers below.
<!-- VERIFICATION_SNAPSHOT_END -->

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

## Ready for Phase 2?

- Code path: **yes** — factory v2, QA gate and the CLI are tested offline.
- Blocked: **R2 destination** (bucket/credentials) and **Pages token** for syncing secrets.
- Recommended first Phase 2 action: decide whether `datto-datasets` moves to the new
  Cloudflare account or the old R2 credentials stay authoritative, then update
  `important.env` and re-run `tools/infra_sync.py --check`.
