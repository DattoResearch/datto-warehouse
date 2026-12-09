# ACTION REQUIRED ON RETURN

_Session: Datto CV marathon + V5 commercial upgrade, 2026-12-08 (Hermes / Cashflow2)._

## 1. GitHub push — RESOLVED (2026-12-09)
Token GitHub diperbarui dengan `Contents: Read and write`; uji tulis API `201`, push berhasil
(`main` = local HEAD), 52 file ter-track, tanpa `.env`/`*.parquet`/`IMPORTANT.txt`.
Riwayat dibersihkan dari 2 commit probe (rebase `--root` + `force-with-lease`).

## 1b. Stripe is NOT used (decision, 2026-12-09)

Stripe does not support Indonesia as a merchant country, so the Stripe rail is **disabled by design**:

- `STRIPE_SECRET_KEY` is intentionally left unset → `/api/stripe/create-session` returns `503 stripe_not_configured`
  and `/api/payment-config` reports `stripe_enabled: false`.
- The checkout UI hides the Stripe tab automatically when `stripe_enabled` is false; card payments go through PayPal.
- The Stripe code stays in the repo (unused, tested) so the rail can be enabled later without a rewrite.
- **Active channels: PayPal (card + PayPal balance) and Solana USDC/USDT.**

## 1c. PayPal is LIVE; Solana verified without spending (2026-12-09)

- **PayPal LIVE** is active: `PAYPAL_MODE="live"` in `wrangler.toml` and the production secrets hold the **live**
  client id / secret (the sandbox pair was used earlier and verified end-to-end by the buyer).
- Proof: `POST /api/paypal/create-order` returns `order_id` with `approve_url` on **www.paypal.com** (no `sandbox.`),
  `GET /api/payment-config` → `paypal_enabled: true`, `paypal_mode: "live"`, `stripe_enabled: false`.
- To go back to testing: set `PAYPAL_MODE="sandbox"`, re-put the sandbox secrets, redeploy.
- **Solana rail verified with zero funds** (`datto-factory/solana_live_probe.py`):
  garbage signature → `400 invalid_signature`; unknown slug → `404 unknown_slug`; well-formed but non-existent
  signature → `404 tx_not_found`; invalid reference → `400`; unknown reference → `200 {found:false}`;
  download without grant → `402 payment_required`; forged grant → `403 invalid_or_expired_grant`;
  retired Gumroad rail → `400 unsupported_payment_method`.
  Amount / mint / anti-replay (`sol:<sig>`) are covered by `tests/test_v5_payments.mjs` with a mocked RPC.
- **No real Solana test has been run** (the user has no balance). The checklist is `CRYPTO_TEST_CHECKLIST.md`.

## 2. Payment env vars to set in Cloudflare Pages (secrets)
Checkout is now 100% on our own site — no Gumroad, no product-by-product setup.

- `PAYPAL_CLIENT_ID` + `PAYPAL_SECRET` (and `PAYPAL_MODE=sandbox` while testing) → enables the PayPal / card tab.
- `STRIPE_SECRET_KEY` (optional) → enables the Stripe tab; without it the API returns `503 stripe_not_configured` and the UI points to PayPal or Solana.
- `SOLANA_MERCHANT_WALLET` + `SOLANA_RPC_URL` are already set in `wrangler.toml`.

Nothing else is required: prices come from `data/datasets.json` via the generated `functions/_lib/catalog.js`.

## 3. Deliberate non-actions
- No bounding boxes invented for photography packs (008/010/013/014): they ship `region_annotations: none`.
- No "audited / guaranteed / benchmark" claims; `QUALITY_REPORT.json` lists only checks actually run.
- Anti-burst dedupe reduced photography pack sizes on purpose (<=2 photos per series).

## 4. Final inventory after V5 (audited)

| dataset | rows | size | audit |
|---|---|---|---|
| `chart-plot-visual-qa-core` | 1,000 | 13.8 MB | OK |
| `botanical-agricultural-leaf-vision` | 738 | 33.5 MB | OK |
| `web-ui-grounding-core` | 699 | 24.4 MB | OK |
| `cookie-consent-modal-traps` | 400 | 3.4 MB | OK |
| `open-document-layout-tables` | 400 | 30.9 MB | OK |
| `invoice-receipt-document-parsing` | 400 | 9.1 MB | OK |
| `traffic-road-sign-urban-vision` | 330 | 43.1 MB | OK |
| `mobile-app-screen-icon-grounding` | 318 | 10.1 MB | OK |
| `enterprise-saas-form-flows` | 314 | 11.2 MB | OK |
| `devtools-terminal-ide-grounding` | 307 | 12.3 MB | OK |
| `retail-shelf-packaging-ocr` | 299 | 31.6 MB | OK |
| `architectural-floorplan-blueprint-cv` | 257 | 19.0 MB | OK |

- Audit: **12/12 pass, 0 failures** (parquet, R2 byte match, HF 200, quality, preview).
- Tests: **22/22** (`tests/test_v4_suite.mjs`).
- Live QA: **42 page loads**, 0 console errors, 0 404s, 0 px mobile overflow.
- `011` confirmed **318/318 frames at 390x844** (mobile-only).
- Bundle: `all-access-pass.parquet` 119,664 bytes, R2 byte-verified.
- Reports: `OVERNIGHT_REPORT.md`, `../datto-factory/AUDIT_REPORT.json`, `../datto-factory/QA_LIVE_REPORT.json`.
