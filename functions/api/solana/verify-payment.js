/**
 * POST /api/solana/verify-payment  { signature, slug }
 * Verifies the on-chain SPL transfer, then issues a download grant (anti-replay via KV).
 */
import { getProduct, jsonResponse, ALL_ACCESS_SLUG, allDatasetSlugs } from '../../_lib/catalog.js';
import { verifySplTransfer } from '../../_lib/solana.js';
import { createGrant, kvAvailable } from '../../_lib/grants.js';

export async function onRequestPost({ request, env }) {
  if (!kvAvailable(env)) return jsonResponse({ error: 'grant_store_unavailable' }, 503);

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ error: 'invalid_json' }, 400);
  }

  const product = getProduct(body.slug);
  if (!product) return jsonResponse({ error: 'unknown_slug' }, 404);

  const verified = await verifySplTransfer({ env, signature: body.signature, expectedPriceUsd: product.priceUsd });
  if (!verified.ok) return jsonResponse({ error: verified.error, ...verified }, verified.status || 403);

  const sig = verified.signature;
  const replayKey = `sol:${sig}`;
  const existing = await env.USED_TX_KV.get(replayKey);
  if (existing) {
    try {
      const prev = JSON.parse(existing);
      if (prev.all_access === true || prev.dataset_slug === product.slug) {
        return jsonResponse({ ok: true, grant_id: prev.grant_id, replay: true, method: 'solana', slug: product.slug });
      }
      return jsonResponse({ error: 'signature_already_redeemed', redeemed_for: prev.dataset_slug || null }, 409);
    } catch {
      return jsonResponse({ error: 'signature_already_redeemed' }, 409);
    }
  }

  // A transfer worth at least the All-Access price unlocks every dataset.
  const worthBundle = verified.received + 0.01 >= Number(getProduct(ALL_ACCESS_SLUG).priceUsd);
  const allAccess = product.slug === ALL_ACCESS_SLUG || worthBundle;

  const grant = await createGrant(env, {
    slugs: allAccess ? allDatasetSlugs() : [product.slug],
    method: 'solana',
    ref: sig,
    amountUsd: verified.received,
    currency: verified.token || 'USDC',
    allAccess,
  });
  if (!grant.ok) return jsonResponse({ error: 'grant_failed', message: grant.error }, grant.status || 500);

  await env.USED_TX_KV.put(
    replayKey,
    JSON.stringify({
      grant_id: grant.grantId,
      dataset_slug: product.slug,
      all_access: allAccess,
      amount_usd: verified.received,
      token: verified.token,
      claimed_at: new Date().toISOString(),
    }),
    { expirationTtl: 60 * 60 * 24 * 30 }
  );

  return jsonResponse({
    ok: true,
    method: 'solana',
    slug: product.slug,
    grant_id: grant.grantId,
    all_access: allAccess,
    received: verified.received,
    token: verified.token,
    signature: sig,
    download_count: allAccess ? allDatasetSlugs().length : 1,
  });
}
