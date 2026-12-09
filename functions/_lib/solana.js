/**
 * On-chain verification of a Solana SPL (USDC/USDT) transfer to the merchant wallet.
 */
import { SOLANA_MINTS } from './catalog.js';

function parseTokenUiAmount(entry) {
  if (!entry || !entry.uiTokenAmount) return 0;
  if (typeof entry.uiTokenAmount.uiAmount === 'number') return entry.uiTokenAmount.uiAmount;
  const raw = Number(entry.uiTokenAmount.amount || 0);
  const decimals = Number(entry.uiTokenAmount.decimals ?? 6);
  return raw / Math.pow(10, decimals);
}

export function rpcCandidates(env) {
  return Array.from(
    new Set(
      [env.SOLANA_RPC_URL, 'https://solana-rpc.publicnode.com', 'https://api.mainnet-beta.solana.com'].filter(Boolean)
    )
  );
}

export async function rpcCall(env, payload) {
  const errors = [];
  let rateLimited = 0;
  for (const rpcUrl of rpcCandidates(env)) {
    // Public RPCs throttle Worker egress with 429; one short retry recovers most of them.
    for (let attempt = 1; attempt <= 2; attempt += 1) {
      try {
        const res = await fetch(rpcUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (res.status === 429 && attempt === 1) {
          rateLimited += 1;
          await new Promise((r) => setTimeout(r, 350));
          continue;
        }
        if (!res.ok) {
          errors.push(`${rpcUrl}:${res.status}`);
          break;
        }
        const json = await res.json();
        if (json && json.error) {
          // -32602 means our signature was malformed: surface it as a 400, never a 502.
          if (Number(json.error.code) === -32602) return { ok: false, status: 400, error: 'invalid_signature' };
          errors.push(`${rpcUrl}:rpc_${json.error.code}`);
          break;
        }
        if (json) return { ok: true, json };
        break;
      } catch (e) {
        errors.push(`${rpcUrl}:exc_${String(e?.message || e).slice(0, 40)}`);
        break;
      }
    }
  }
  const onlyThrottled = rateLimited > 0 && errors.every((e) => e.endsWith(':429'));
  return { ok: false, status: onlyThrottled ? 503 : 502, error: onlyThrottled ? 'rpc_rate_limited' : 'rpc_unavailable', errors };
}

export async function verifySplTransfer({ env, signature, expectedPriceUsd }) {
  const cleanSig = String(signature || '').trim().replace(/[^1-9A-HJ-NP-Za-km-z]/g, '');
  if (!cleanSig || cleanSig.length < 32) return { ok: false, status: 400, error: 'invalid_signature' };
  if (!env.SOLANA_MERCHANT_WALLET) return { ok: false, status: 500, error: 'merchant_wallet_missing' };

  const rpc = await rpcCall(env, {
    jsonrpc: '2.0',
    id: 1,
    method: 'getTransaction',
    params: [cleanSig, { encoding: 'jsonParsed', commitment: 'confirmed', maxSupportedTransactionVersion: 0 }],
  });
  if (!rpc.ok) return { ok: false, status: rpc.status || 502, error: rpc.error || 'rpc_unavailable', detail: rpc.errors };

  const tx = rpc.json?.result;
  if (!tx || !tx.meta) return { ok: false, status: 404, error: 'tx_not_found' };
  if (tx.meta.err !== null) return { ok: false, status: 403, error: 'tx_failed' };

  const accepted = new Map([
    [SOLANA_MINTS.USDT, 'USDT'],
    [SOLANA_MINTS.USDC, 'USDC'],
  ]);
  const preMap = new Map();
  for (const pre of tx.meta.preTokenBalances || []) {
    if (pre.owner === env.SOLANA_MERCHANT_WALLET && accepted.has(pre.mint)) {
      preMap.set(`${pre.accountIndex}:${pre.mint}`, parseTokenUiAmount(pre));
    }
  }

  let received = 0;
  let token = null;
  for (const post of tx.meta.postTokenBalances || []) {
    if (post.owner === env.SOLANA_MERCHANT_WALLET && accepted.has(post.mint)) {
      const delta = parseTokenUiAmount(post) - (preMap.get(`${post.accountIndex}:${post.mint}`) || 0);
      if (delta > 0) {
        received += delta;
        token = accepted.get(post.mint);
      }
    }
  }

  if (received + 0.01 < Number(expectedPriceUsd)) {
    return { ok: false, status: 403, error: 'insufficient_amount', expected: Number(expectedPriceUsd), received: Number(received.toFixed(6)), token };
  }

  return { ok: true, signature: cleanSig, received: Number(received.toFixed(6)), token, slot: tx.slot ?? null };
}
