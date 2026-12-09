# Datto Data Warehouse (V3 — instant checkout, no third-party storefront)

Production **AI & Multimodal Dataset Marketplace** on **Cloudflare Pages + Pages Functions + R2 + KV**.
No build step. Every payment rail is hosted on this site and verified server-side.

## Architecture

- **Frontend (static)**: HTML5 + Tailwind + vanilla ES modules (`index.html`, `catalog.html`, `dataset.html`, `checkout.html`, `roadmap.html`).
- **Checkout (`checkout.html` + `js/checkout.js`)** — three instant tabs:
  1. **PayPal / card** — PayPal Orders v2 via the official JS SDK (`createOrder` → `/api/paypal/create-order`, `onApprove` → `/api/paypal/capture-order`).
  2. **Stripe** — dynamic Checkout Session (`/api/stripe/create-session`), auto-verified on return via `?stripe_session_id=`.
     **Disabled by design:** Stripe does not support Indonesian merchants, so `STRIPE_SECRET_KEY` stays unset,
     the API answers `503 stripe_not_configured`, and the checkout hides this tab. Card payments run through PayPal.
  3. **Solana** — 1-click `transferChecked` (USDC/USDT) with an ephemeral `reference` key, plus a Solana Pay QR polled every 3 s by `/api/check-solana-ref`.
- **Price authority**: `functions/_lib/catalog.js` is GENERATED from `data/datasets.json`
  (`datto-factory/generate_catalog_module.py`). The browser never sends a price; the server
  recalculates it for every order.

## Payment endpoints

| endpoint | method | purpose |
|---|---|---|
| `/api/payment-config` | GET | public config: PayPal client id + mode, `stripe_enabled`, Solana recipient/mints/RPC |
| `/api/paypal/create-order` | POST `{slug}` | OAuth2 + Orders v2 create, `custom_id = slug`, returns `order_id` (+ `approve_url` fallback) |
| `/api/paypal/capture-order` | POST `{order_id, slug}` | capture, require `COMPLETED` + exact USD + matching `custom_id`, anti-replay, issue **grant** |
| `/api/stripe/create-session` | POST `{slug}` | `503 stripe_not_configured` when no secret; otherwise dynamic `price_data` session |
| `/api/stripe/verify-session` | POST `{session_id, slug}` | require `payment_status=paid` + exact `amount_total` + `metadata.slug`, issue **grant** |
| `/api/solana/verify-payment` | POST `{signature, slug}` | `getTransaction`, merchant ATA delta ≥ price, anti-replay, issue **grant** |
| `/api/check-solana-ref` | GET `?ref=&slug=` | Solana Pay polling; with `slug` it verifies and returns a **grant** |
| `/api/download` | POST `{dataset_slug, grant_id}` | streams `<slug>.parquet` from R2; All-Access returns a 17-file manifest |

A **grant** is a 7-day KV token (`grant:<id>`) issued only after money is verified.
`/api/download` never trusts a bare slug. All-Access grants cover all 17 slugs.

## Environment (Cloudflare Pages)

**Bindings**
- `DATASET_BUCKET` → R2 bucket `datto-datasets`
- `USED_TX_KV` → KV namespace (grants + anti-replay)

**Secrets** (encrypted, never committed)
- `PAYPAL_CLIENT_ID`, `PAYPAL_SECRET` (set `PAYPAL_MODE=sandbox` for tests)
- `STRIPE_SECRET_KEY` (optional — Stripe tab shows a clear message when absent)

**Vars**
- `PAYPAL_MODE` — currently `live` (set `sandbox` + the sandbox secrets to test)
- `SOLANA_MERCHANT_WALLET`, `SOLANA_RPC_URL` (`https://solana-rpc.publicnode.com` primary, one 429 retry + mainnet-beta fallback)
- `DISCORD_OR_TELEGRAM_WEBHOOK_URL` (optional)

## Tests

```bash
node tests/test_v5_payments.mjs     # payment rails + grants + download
node tests/test_v4_suite.mjs        # site/API surface
```

## Deploy

```bash
cd "Web Design/datto-warehouse"
npx wrangler pages deploy . --project-name=datto-warehouse --branch=main
```
