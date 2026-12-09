/**
 * POST /api/download
 * Streams a private R2 Parquet file, but ONLY against a server-verified payment grant
 * (PayPal capture, Stripe paid session, or an on-chain Solana SPL transfer).
 *
 * Body shapes:
 *   { dataset_slug, grant_id }                       -> stream that file
 *   { dataset_slug: "all-access-pass", grant_id }    -> JSON manifest of the 17 files
 *   { dataset_slug, grant_id, download_slug: "x" }   -> stream one file unlocked by all-access
 *   { dataset_slug, payment_method: "solana_spl", tx_signature } -> legacy direct verify
 */

import { ALL_ACCESS_SLUG, allDatasetSlugs, getProduct, jsonResponse } from '../_lib/catalog.js';
import { bumpDownloadCount, grantAllows, kvAvailable, readGrant } from '../_lib/grants.js';
import { verifySplTransfer } from '../_lib/solana.js';

function streamFile(env, objectKey) {
  return env.DATASET_BUCKET.get(objectKey);
}

export async function onRequestPost({ request, env }) {
  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ error: 'invalid_json' }, 400);
  }

  const product = getProduct(body.dataset_slug);
  if (!product) return jsonResponse({ error: 'unknown_slug' }, 404);

  if (!env.DATASET_BUCKET) return jsonResponse({ error: 'r2_binding_missing' }, 500);

  let grant = null;

  if (body.grant_id) {
    if (!kvAvailable(env)) return jsonResponse({ error: 'grant_store_unavailable' }, 503);
    grant = await readGrant(env, body.grant_id);
    if (!grant) return jsonResponse({ error: 'invalid_or_expired_grant' }, 403);
  } else if (body.payment_method === 'solana_spl' && body.tx_signature) {
    const verified = await verifySplTransfer({
      env,
      signature: body.tx_signature,
      expectedPriceUsd: product.priceUsd,
    });
    if (!verified.ok) return jsonResponse({ error: verified.error, ...verified }, verified.status || 403);

    const allAccess =
      product.slug === ALL_ACCESS_SLUG ||
      verified.received + 0.01 >= Number(getProduct(ALL_ACCESS_SLUG).priceUsd);

    // Anti-replay: a signature may be reused only for the slug it was redeemed for.
    if (kvAvailable(env)) {
      const kvKey = `sol:${verified.signature}`;
      const existing = await env.USED_TX_KV.get(kvKey);
      if (existing) {
        try {
          const prev = JSON.parse(existing);
          const sameSlug = prev.dataset_slug === product.slug;
          if (!prev.all_access && !sameSlug && !allAccess) {
            return jsonResponse({ error: 'signature_already_redeemed', redeemed_for: prev.dataset_slug || null }, 403);
          }
        } catch {
          return jsonResponse({ error: 'signature_already_redeemed' }, 403);
        }
      } else {
        await env.USED_TX_KV.put(
          kvKey,
          JSON.stringify({
            dataset_slug: product.slug,
            all_access: allAccess,
            amount_usd: verified.received,
            token: verified.token,
            claimed_at: new Date().toISOString(),
          }),
          { expirationTtl: 60 * 60 * 24 * 30 }
        );
      }
    }

    grant = {
      all_access: allAccess,
      slugs: [product.slug],
      method: 'solana',
      ref: verified.signature,
    };
  } else if (body.payment_method) {
    return jsonResponse(
      { error: 'unsupported_payment_method', supported: ['solana_spl'], note: 'PayPal and Stripe releases are issued as grant_id by their verify endpoints.' },
      400
    );
  } else {
    return jsonResponse(
      { error: 'payment_required', message: 'Provide a grant_id issued by /api/paypal/capture-order, /api/stripe/verify-session or /api/solana/verify-payment.' },
      402
    );
  }

  // All-Access: JSON manifest so the buyer can pull every pack with the same grant.
  if (product.slug === ALL_ACCESS_SLUG && !body.download_slug) {
    if (!grantAllows(grant, ALL_ACCESS_SLUG) && grant.all_access !== true) {
      return jsonResponse({ error: 'grant_does_not_cover_bundle' }, 403);
    }
    const files = allDatasetSlugs().map((slug) => ({
      slug,
      title: getProduct(slug).title,
      price_usd: getProduct(slug).priceUsd,
      endpoint: '/api/download',
      body: { dataset_slug: slug, grant_id: body.grant_id || null },
    }));
    await bumpDownloadCount(env, grant);
    return jsonResponse({
      ok: true,
      bundle: ALL_ACCESS_SLUG,
      method: grant.method || null,
      files,
      count: files.length,
      note: 'POST each body to /api/download with the same grant_id to receive the Parquet file.',
    });
  }

  const targetSlug = getProduct(body.download_slug || product.slug);
  if (!targetSlug) return jsonResponse({ error: 'unknown_download_slug' }, 404);
  if (!grantAllows(grant, targetSlug.slug)) {
    return jsonResponse({ error: 'grant_does_not_cover_slug', slug: targetSlug.slug }, 403);
  }

  const objectKey = `${targetSlug.slug}.parquet`;
  const object = await streamFile(env, objectKey);
  if (!object) return jsonResponse({ error: 'asset_missing_in_r2', key: objectKey }, 404);

  await bumpDownloadCount(env, grant);

  const headers = new Headers();
  headers.set('Content-Type', 'application/octet-stream');
  headers.set('Content-Disposition', `attachment; filename="${objectKey}"`);
  headers.set('Cache-Control', 'private, no-store');
  headers.set('X-Datto-Grant', grant.grantId || 'solana-direct');
  if (typeof object.size === 'number') headers.set('Content-Length', String(object.size));

  return new Response(object.body, { status: 200, headers });
}
