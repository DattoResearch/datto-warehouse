# Crypto test checklist — Solana USDC/USDT (small amount)

Manual, real-money smoke test. Do it with the **smallest sensible amount** on a pack you own anyway
(e.g. `cookie-consent-modal-traps`, $39) or with the bundle ($199) only when you are ready.

Rules: AETHER/datto is non-custodial — the site never holds a key. You sign in your own wallet.

## 0. Before you start
- [ ] Wallet installed (Phantom / Solflare / Backpack) and switched to **Solana Mainnet**.
- [ ] Wallet holds the token you will pay with (**USDC** or **USDT** on Solana) **plus** ~0.01 SOL for fees.
- [ ] Note your wallet address and the amount you intend to send — you will compare it afterwards.

## 1. Open checkout
- [ ] `https://datto-warehouse.pages.dev/checkout?slug=<slug>`
- [ ] Order summary shows the expected title and price.
- [ ] Tab **⚡ Solana** opens; token toggle shows **USDC** (default) or **USDT**.

## 2. Pay (1-click path)
- [ ] Press **Connect Wallet & Pay <price> USDC**.
- [ ] Wallet popup shows: recipient `FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs`,
      amount = price, token = the SPL mint, plus a tiny fee.
- [ ] Approve. The button text moves through *Approve in wallet… → Confirming on-chain… → verifying amount…*.
- [ ] Download panel appears: **"Solana transfer verified"**.

## 3. Record the evidence (needed to verify server-side)
- [ ] **Transaction signature** (base58, 64–88 chars).
- [ ] **Amount** actually transferred and **token** (USDC or USDT).
- [ ] **Slot / block time** from the explorer.

## 4. Verify independently
```bash
# a) on-chain, in the explorer
https://solscan.io/tx/<SIGNATURE>

# b) server-side verification (should return a grant_id)
curl -sS -X POST https://datto-warehouse.pages.dev/api/solana/verify-payment \
  -H "Content-Type: application/json" \
  -d '{"signature":"<SIGNATURE>","slug":"<SLUG>"}'

# c) download with the grant (writes <slug>.parquet)
curl -sS -X POST https://datto-warehouse.pages.dev/api/download \
  -H "Content-Type: application/json" \
  -d '{"dataset_slug":"<SLUG>","grant_id":"<GRANT_ID>"}' -o pack.parquet
```

## 5. Expected results
| step | expected |
|---|---|
| underpayment (e.g. 1 USDC for a $39 pack) | `403 insufficient_amount` |
| correct amount | `200` + `grant_id`, `all_access: false` |
| replay for a **different** slug | `409 signature_already_redeemed` |
| replay for the **same** slug | `200` (re-download allowed) |
| transfer ≥ All-Access price | `200`, `all_access: true` (unlocks all 17) |
| wallet signature with no transfer | `404 tx_not_found` or `403 insufficient_amount` |

## 6. If something fails
- `404 tx_not_found` right after paying → wait 5–10 s (confirmation) and retry; the QR poller retries every 3 s.
- `403 insufficient_amount` → the merchant wallet did not receive the full price (wrong token, wrong amount, or fee deducted).
- `409 signature_already_redeemed` → that signature was already used for another slug; use a fresh transfer.
- Record the signature + the JSON error and send it back; nothing is silently retried with money.

## 7. QR path (no browser wallet)
- [ ] Open the same checkout URL on desktop, choose Solana, scan the QR with the phone wallet.
- [ ] Amount / token / reference are embedded in the Solana Pay URL — do not edit them.
- [ ] After sending, the page unlocks automatically (polling `/api/check-solana-ref?ref=…&slug=…` every 3 s).
