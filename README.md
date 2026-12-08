# Datto Data Warehouse (V2)

Production-ready **AI & Multimodal Dataset Marketplace** built for **Cloudflare Pages**, **Cloudflare Pages Functions**, **Cloudflare R2**, and **Cloudflare KV** with zero build step required.

## Architecture Overview

- **Frontend (Static)**: Semantic HTML5 + Tailwind CSS + Vanilla ES6 Modules (`index.html`, `catalog.html`, `dataset.html`, `roadmap.html`, `checkout.html`).
- **Zero-Copy-Paste Checkout**:
  - **Gumroad Auto-Redirect**: `checkout.html?slug=<slug>&gumroad_key={license_key}&auto_download=1` triggers instant verification & R2 download on redirect.
  - **Solana One-Click Wallet Adapter + Ephemeral QR Polling**: `@solana/web3.js` builds `CreateAssociatedTokenAccountIdempotent` (when needed) + SPL `transferChecked`, while mobile QR scans embed a session `reference` public key polled every 3s via `GET /api/check-solana-ref`.
- **Backend (`functions/api/`)**:
  - `POST /api/download`: Validates Gumroad License Keys (`v2/licenses/verify`) or on-chain Solana SPL USDT/USDC transactions, enforces anti-replay & All-Access cross-slug unlock in `USED_TX_KV`, and streams `<slug>.parquet` directly from private `DATASET_BUCKET` (R2).
  - `GET /api/check-solana-ref`: Polls Solana Mainnet RPC `getSignaturesForAddress` for confirmed ephemeral Solana Pay `reference` keys.
  - `POST /api/request-dataset`: Validates custom dataset requests, rate-limits spam via KV, stores records in `USED_TX_KV`, and optionally notifies `DISCORD_OR_TELEGRAM_WEBHOOK_URL`.

---

## Live R2 Dataset Objects (`datto-datasets`)

1. `web-ui-grounding-core.parquet` (`$79`)
2. `cookie-consent-modal-traps.parquet` (`$39`)
3. `verified-mcp-tool-schemas.parquet` (`$59`)
4. `spot-margin-volatility-trajectories.parquet` (`$69`)
5. `all-access-pass.parquet` (`$199` Launch Bundle)

---

## Gumroad Auto-Redirect Configuration

In your Gumroad Product → **Content / Redirect URL**, configure the post-purchase redirect URL to:

```text
https://datto-warehouse.pages.dev/checkout.html?slug=web-ui-grounding-core&gumroad_key={license_key}&auto_download=1
```

When a buyer completes payment, Gumroad automatically redirects them back to Datto with their License Key and starts the `.parquet` download immediately.

---

## Cloudflare Pages Deployment Guide

1. **Create Cloudflare KV Namespace**:
   ```bash
   npx wrangler kv namespace create USED_TX_KV
   ```
   Copy the returned `id` into `wrangler.toml`.
2. **Configure Cloudflare Pages Bindings & Variables**:
   - **R2 Bucket Binding**: `DATASET_BUCKET` → `datto-datasets`
   - **KV Namespace Binding**: `USED_TX_KV` → your created KV namespace
   - **Env Vars**: `SOLANA_MERCHANT_WALLET=FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs`, `SOLANA_RPC_URL=https://api.mainnet-beta.solana.com`, optional `GUMROAD_PRODUCT_ID_002`, `GUMROAD_PRODUCT_ID_003`, `GUMROAD_PRODUCT_ID_004`, `GUMROAD_ALL_ACCESS_PRODUCT_ID`, `DISCORD_OR_TELEGRAM_WEBHOOK_URL`.
3. **Push to GitHub & Deploy**:
   ```bash
   git push -u origin main
   npx wrangler pages deploy . --project-name=datto-warehouse
   ```
