# Datto Data Warehouse

Production-ready **AI & Multimodal Dataset Marketplace** built for **Cloudflare Pages**, **Cloudflare Pages Functions**, **Cloudflare R2**, and **Cloudflare KV** with zero build step required.

## Architecture Overview

- **Frontend (Static)**: Semantic HTML5 + Tailwind CSS + Vanilla ES6 Modules (`index.html`, `catalog.html`, `dataset.html`, `roadmap.html`, `checkout.html`).
- **Backend (`functions/api/`)**:
  - `POST /api/download`: Validates Gumroad License Keys (`v2/licenses/verify`) or on-chain Solana SPL USDT/USDC transactions, enforces anti-replay & single-dataset binding in `USED_TX_KV`, and streams `<slug>.parquet` directly from private `DATASET_BUCKET` (R2).
  - `POST /api/request-dataset`: Validates custom dataset requests, rate-limits spam via KV, stores records in `USED_TX_KV`, and optionally notifies `DISCORD_OR_TELEGRAM_WEBHOOK_URL`.

---

## Step-by-Step Deployment Guide

### 1. Create Cloudflare R2 Bucket & Upload Datasets
1. In the **Cloudflare Dashboard → R2**, ensure your private bucket `datto-datasets` exists.
2. Upload each dataset file using the exact `<slug>.parquet` naming matching `data/datasets.json`:
   - `web-ui-grounding-core.parquet`
   - `enterprise-saas-form-flows.parquet`
   - `botanical-leaf-health.parquet`
   - `cookie-consent-traps.parquet`
   - `verified-mcp-servers.parquet`
   - `spot-margin-volatility.parquet`
   - `all-access-pass.parquet` (bundle archive/parquet)
   *(Do **not** enable public R2 bucket access — `/api/download` streams files securely.)*

### 2. Create Cloudflare KV Namespace
```bash
npx wrangler kv namespace create USED_TX_KV
```
Copy the returned `id` into `wrangler.toml` under `[[kv_namespaces]]` (and bind `USED_TX_KV` in Cloudflare Pages → **Settings → Functions → Bindings**).

### 3. Configure Environment Variables
In **Cloudflare Pages → Settings → Environment variables** (Production & Preview), configure:

| Variable | Description |
| :--- | :--- |
| `SOLANA_MERCHANT_WALLET` | `FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs` (Solana Mainnet SPL USDT/USDC receiver) |
| `SOLANA_RPC_URL` | Solana Mainnet RPC (e.g., Helius, QuickNode, or `https://api.mainnet-beta.solana.com`) |
| `GUMROAD_ALL_ACCESS_PRODUCT_ID` | *(Optional)* Gumroad Product ID for the `$249` All-Access Pass |
| `DISCORD_OR_TELEGRAM_WEBHOOK_URL` | *(Optional)* Webhook URL for custom dataset request notifications |

And add the **Bindings**:
- **R2 Bucket Binding**: Variable name `DATASET_BUCKET` → `datto-datasets`
- **KV Namespace Binding**: Variable name `USED_TX_KV` → your created KV namespace

### 4. Update Frontend Configuration (`js/config.js`)
Edit `js/config.js` with:
- Your `SOLANA_MERCHANT_WALLET` (`FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs`)
- Your live `GUMROAD.productUrls` checkout links (with License Key generation enabled on Gumroad)
- Your `HUGGINGFACE_ORG_URL` and `SUPPORT_EMAIL`

### 5. Deploy to Cloudflare Pages
```bash
npx wrangler pages deploy . --project-name=datto-warehouse
```
Or connect your GitHub repository in **Cloudflare Pages** with:
- **Build command**: *(leave blank / none)*
- **Build output directory**: `datto-warehouse` (or `.` if repo root is `datto-warehouse/`)

### 6. Local Development & Testing
```bash
# Static UI preview
npx serve .

# Full-stack local preview with Cloudflare Pages Functions, R2 & KV emulation
npx wrangler pages dev .
```
