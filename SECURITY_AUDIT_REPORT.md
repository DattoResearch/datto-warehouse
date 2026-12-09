# Datto Warehouse — Security Audit Report

_Date: 2026-12-09 · Target: `https://datto-warehouse.pages.dev` · Scope: checkout, payment rails, download, edge headers_

Everything below was executed, not assumed. Suites: `tests/test_security_redteam.mjs` (9 offline + 2 live),
`tests/test_v5_payments.mjs`, `tests/test_v4_suite.mjs`, `audit_zero_disk.py`, `qa_live.py`.

---

## 1. Protection layers applied

### Edge & browser
| Layer | Implementation |
|---|---|
| CSP | `functions/_middleware.js` + `_headers`; `default-src 'self'`, explicit allow-list for PayPal, Tailwind CDN, unpkg, cdnjs, Google Fonts, and the two Solana RPC hosts. `object-src 'none'`, `base-uri 'self'`, `frame-ancestors 'none'`. **No `unsafe-eval`** anywhere. |
| Inline scripts | Audited every page: **0** inline `<script>` blocks and **0** inline event handlers, so `script-src` needs no `unsafe-inline`. |
| Transport / browser headers | HSTS (1 year, includeSubDomains, preload), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Cross-Origin-Opener-Policy: same-origin-allow-popups` (keeps the PayPal popup working), `Cross-Origin-Resource-Policy: same-site`, `Permissions-Policy` with `payment=(self paypal...)`, `X-Permitted-Cross-Domain-Policies: none`. |
| API caching | Every `/api/*` response (and `_headers` rule) sets `Cache-Control: no-store, no-cache, must-revalidate, private`, `Pragma: no-cache`, `Expires: 0`. |
| CORS | Allow-list only: own origin, `*.datto-warehouse.pages.dev`, and `localhost`/`127.0.0.1` for dev. Wildcard `*` is stripped even if a handler sets it. Foreign `Origin` → `403 origin_not_allowed`. |

### Input handling
| Layer | Implementation |
|---|---|
| Body limits | 16 KB (`BODY_LIMIT_BYTES`); declared `Content-Length` and actual bytes both checked → `413`. |
| Content type | POST without `application/json` → `415 unsupported_media_type`. |
| Method allow-list | Per-route table; anything else → `405 method_not_allowed` + `Allow` header. |
| Schema validation | `SLUG_RE`, `ORDER_ID_RE`, `SESSION_ID_RE`, `SIGNATURE_RE`, `REFERENCE_RE`, `GRANT_ID_RE` — strict regex + type checks before any lookup. |
| Prototype pollution | `hasProtoPollution()` walks the parsed object (depth ≤ 6) and rejects `__proto__` / `constructor` / `prototype` → `400`. |
| Price authority | Every amount comes from `functions/_lib/catalog.js` (generated from `data/datasets.json`). Client-sent `amount`, `price`, `currency`, `all_access` are ignored by design. |

### Payments & entitlements
| Layer | Implementation |
|---|---|
| PayPal capture | Requires `capture.status === COMPLETED`, `currency_code === USD`, exact `value` match, and `custom_id === requested slug`. |
| PayPal anti-replay | `pp:<order_id>` in KV; same order reused for another slug → `409 order_already_redeemed`. |
| Stripe | Disabled by design (no `STRIPE_SECRET_KEY`) → `503 stripe_not_configured`; same amount/slug checks in code if enabled. |
| Solana verification | `meta.err === null`, mint ∈ {USDC, USDT}, owner === merchant wallet, net ATA delta ≥ catalog price with **no 0.01 slop** (float epsilon only). |
| Solana anti-replay | `sol:<signature>` claim written **before** the grant and read back (write-then-read claim) → concurrent duplicates get `409`. |

### Grants & download
| Layer | Implementation |
|---|---|
| Entropy | 32 random bytes from `crypto.getRandomValues` → 64 hex chars (256-bit) grant ids. |
| TTL / quota | 7 days; max 12 downloads per grant (`max_downloads`), both enforced on every call. |
| Path traversal | `dataset_slug`/`download_slug` must match `^[a-z0-9][a-z0-9-]{0,63}$`; the R2 key is built from the **catalog** slug, never from raw input. |
| Entitlement | Single-dataset grant cannot read another slug (`403`); only `all_access` grants unlock all 17. |
| Error hygiene | Structured codes only (`error: 'invalid_or_expired_grant'`); no stacks, no RPC URLs, no upstream JSON. |

### Abuse prevention
| Layer | Implementation |
|---|---|
| Rate limits | Per-IP fixed window: create/capture 20/min, Solana verify 20/min, download 30/min, ref-poll 60/min. Per-isolate counter (authoritative in-isolate) + KV counter (cross-isolate). |
| 429 shape | `429` + `Retry-After`. Unit tests bypass the limiter because they call handlers directly. |

---

## 2. Red-team results — 10 attack simulations

| # | Attack vector | Expected | Actual (this run) | Status |
|---|---|---|---|---|
| 1 | Price/currency tampering (`amount:0.01, price:0, currency:IDR, all_access:true`) on `create-order` and `verify-payment` | Ignored; server charges $199 USD | `create-order` → `200`, order value `199.00 USD`, `custom_id: all-access-pass`; Solana underpay → `403 insufficient_amount` | ✅ BLOCKED |
| 2 | PayPal order replay + cross-slug escalation ($79 order → $199 bundle) | `403`/`409` | replay → `409 order_already_redeemed`; `custom_id` mismatch → `409 slug_mismatch`; bundle download with cheap grant → `403` | ✅ BLOCKED |
| 3 | Solana: underpay / fake mint / wrong recipient / failed tx / replay | `403`/`409` | `403 insufficient_amount`, `403 insufficient_amount` (mint not accepted), `403 insufficient_amount` (foreign owner), `403 tx_failed`, `409 signature_already_redeemed` | ✅ BLOCKED |
| 4 | Path traversal / arbitrary file read (`../../etc/passwd`, `../wrangler.toml`, `%2e%2e%2f`, null byte, backslashes) | `400`/`404` | All 8 payloads `400 invalid_slug_format`; no filesystem echo | ✅ BLOCKED |
| 5 | Grant abuse: forged/empty/random grant, cross-slug, expired, quota-exhausted | `400`/`403` | `400 invalid_grant_id` (empty/number/object), `403 invalid_or_expired_grant`, `403 grant_does_not_cover_slug`, `403 grant_expired`, `403 grant_exhausted` | ✅ BLOCKED |
| 6 | Race condition: 10 parallel verifications of one signature | ≤1 grant | exactly 1 grant, 9× `409` | ✅ BLOCKED |
| 7 | XSS / SQLi / NoSQLi / prototype pollution across all endpoints | `4xx`, no reflection, no 500 | All `4xx`; payload never reflected; `Object.prototype.admin` stays `undefined` | ✅ BLOCKED |
| 8 | Evil origin, method tampering, oversized payload | `403`/`405`/`413` | `403 origin_not_allowed` (no ACAO header), `DELETE`/`PUT`/`PATCH` → `405` (+`Allow`), 120 KB body → `413`, `text/plain` → `415` | ✅ BLOCKED |
| 9 | Rate-limit stress (same IP, repeated requests) | `429` + `Retry-After` | First `429` at request 31 (limit 30), `Retry-After: 60` | ✅ BLOCKED |
| 10 | Live production probe (headers, CORS, method, traversal, payload DoS, live 429) | All hardened live | CSP/HSTS/XFO/nosniff/Referrer/Cache-Control present on `https://datto-warehouse.pages.dev`; evil origin `403`; `DELETE` `405`; traversal `400`; 120 KB `413`; live rate limit `429` | ✅ BLOCKED |

Live run output: `11 passed, 0 failed` (9 offline + SIM 10 & 10b live).

---

## 3. Zero-regression verification

| Suite | Result |
|---|---|
| `node tests/test_security_redteam.mjs` | **9 passed, 0 failed** (offline) |
| `node tests/test_security_redteam.mjs --live …` | **11 passed, 0 failed** |
| `node tests/test_v5_payments.mjs` | **30 passed, 0 failed** |
| `node tests/test_v4_suite.mjs` | **19 passed, 0 failed** |
| `python3 audit_zero_disk.py` | **17 datasets, 0 failures** |
| `python3 qa_live.py` | **52 pages, 0 problems** (0 console errors, 0 px mobile overflow) |
| PayPal live order | `create-order` → `200`, `approve_url` on `www.paypal.com` |
| Stripe | still disabled: `503 stripe_not_configured`, tab hidden |
| All-Access Vault | manifest still returns all 17 files with one grant |

Two test expectations were intentionally updated to match the stricter behaviour:
traversal now returns `400` (was `404`) and a missing R2 binding returns `503` (was `500`).
No functional regression: the buyer path (PayPal → grant → stream) was exercised live.

---

## 4. Secret hygiene

| Check | Result |
|---|---|
| `IMPORTANT.txt` inside repo? | **No** (outside the repo tree) |
| Tracked files containing `PAYPAL_SECRET` value | **0** |
| Tracked files containing `PAYPAL_CLIENT_ID` value | **0** |
| Tracked `.env` / `*important*` files | **0** (`*important*`, `.env*`, `*.parquet`, `raw/`, `clean/` git-ignored) |
| Secrets in report/logs | none — only masked identifiers (length / 4-char prefix) were ever printed |

---

## 5. Residual risks (honest list)

1. **`style-src 'unsafe-inline'` is required** by the Tailwind Play CDN and PayPal's button styling. Removing it means pre-building the CSS, which is a separate change.
2. **Rate limiting is per-isolate + best-effort KV.** A globally consistent limiter needs a Durable Object or Cloudflare's native rate-limit binding; current design stops bursts and casual abuse, not a distributed botnet.
3. **Solana real-money path still untested** (no wallet balance). Code-level verification and every negative case pass; the positive case needs one small transfer (`CRYPTO_TEST_CHECKLIST.md`).
4. **`/api/request-dataset`** was left functionally unchanged (it already rate-limits via KV); it now also sits behind the global middleware, but it was not part of the modelled threat set.
5. **KV write-then-read claim** is the strongest primitive available without Durable Objects; under extreme cross-colo races two grants are theoretically possible, though the write is idempotent per signature and downloads remain entitlement-checked.
