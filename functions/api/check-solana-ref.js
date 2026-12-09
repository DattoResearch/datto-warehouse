/**
 * GET /api/check-solana-ref?ref=<base58>&slug=<dataset-slug>
 * Polls getSignaturesForAddress for an ephemeral Solana Pay reference key.
 * When a confirmed signature is found AND a slug is supplied, it verifies the transfer
 * and returns a download grant so the buyer can download without a second step.
 */
import { ALL_ACCESS_SLUG, allDatasetSlugs, getProduct, jsonResponse } from '../_lib/catalog.js';
import { rpcCall, verifySplTransfer } from '../_lib/solana.js';
import { createGrant, kvAvailable } from '../_lib/grants.js';
import { REFERENCE_RE } from '../_lib/security.js';

export async function onRequestGet({ request, env }) {
  const url = new URL(request.url);
  const ref = String(url.searchParams.get('ref') || '').trim();
  const slugParam = url.searchParams.get('slug');

  if (!REFERENCE_RE.test(ref)) return jsonResponse({ found: false, error: 'invalid_reference' }, 400);

  const rpc = await rpcCall(env, {
    jsonrpc: '2.0',
    id: 1,
    method: 'getSignaturesForAddress',
    params: [ref, { limit: 5, commitment: 'confirmed' }],
  });
  if (!rpc.ok) return jsonResponse({ found: false, error: 'rpc_unavailable' }, 502);

  const list = Array.isArray(rpc.json.result) ? rpc.json.result : [];
  const confirmed = list.find((item) => item && item.err === null && item.signature);
  if (!confirmed) return jsonResponse({ found: false });

  const out = { found: true, signature: confirmed.signature, slot: confirmed.slot ?? null };

  if (slugParam) {
    const product = getProduct(slugParam);
    if (!product) return jsonResponse({ ...out, error: 'unknown_slug' }, 404);
    if (!kvAvailable(env)) return jsonResponse({ ...out, error: 'grant_store_unavailable' }, 503);

    const verified = await verifySplTransfer({ env, signature: confirmed.signature, expectedPriceUsd: product.priceUsd });
    if (!verified.ok) return jsonResponse({ ...out, verified: false, error: verified.error }, verified.status || 402);

    const replayKey = `sol:${verified.signature}`;
    const existing = await env.USED_TX_KV.get(replayKey);
    if (existing) {
      try {
        const prev = JSON.parse(existing);
        if (prev.all_access === true || prev.dataset_slug === product.slug) {
          return jsonResponse({ ...out, verified: true, grant_id: prev.grant_id, replay: true });
        }
        return jsonResponse({ ...out, verified: false, error: 'signature_already_redeemed' }, 409);
      } catch {
        return jsonResponse({ ...out, verified: false, error: 'signature_already_redeemed' }, 409);
      }
    }

    const worthBundle = verified.received + 1e-9 >= Number(getProduct(ALL_ACCESS_SLUG).priceUsd);
    const allAccess = product.slug === ALL_ACCESS_SLUG || worthBundle;
    const grant = await createGrant(env, {
      slugs: allAccess ? allDatasetSlugs() : [product.slug],
      method: 'solana',
      ref: verified.signature,
      amountUsd: verified.received,
      currency: verified.token || 'USDC',
      allAccess,
    });
    if (!grant.ok) return jsonResponse({ ...out, verified: false, error: 'grant_failed' }, 500);

    await env.USED_TX_KV.put(
      replayKey,
      JSON.stringify({ grant_id: grant.grantId, dataset_slug: product.slug, all_access: allAccess, amount_usd: verified.received, token: verified.token }),
      { expirationTtl: 60 * 60 * 24 * 30 }
    );

    return jsonResponse({ ...out, verified: true, grant_id: grant.grantId, all_access: allAccess, received: verified.received, token: verified.token });
  }

  return jsonResponse(out);
}
