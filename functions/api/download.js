/**
 * POST /api/download — streams a private R2 Parquet file.
 *
 * Security: accepts only a server-issued grant (or a directly verified Solana proof),
 * validates the slug against the catalog whitelist, and enforces grant expiry + quota.
 * Error bodies never contain upstream payloads, RPC URLs or stack traces.
 */

import { ALL_ACCESS_SLUG, allDatasetSlugs, getProduct, includedSlugs, isBundle, isPurchasable, jsonResponse } from '../_lib/catalog.js';
import { bumpDownloadCount, claimReplayKey, grantAllows, kvAvailable, readGrant } from '../_lib/grants.js';
import { errorResponse, isSafeSlug, readJsonBody } from '../_lib/security.js';
import { verifySplTransfer } from '../_lib/solana.js';

const STREAM_HEADERS = {
  'Content-Type': 'application/octet-stream',
  'Cache-Control': 'private, no-store, no-cache, must-revalidate',
  Pragma: 'no-cache',
};

export async function onRequestPost({ request, env }) {
  const parsed = await readJsonBody(request);
  if (!parsed.ok) return errorResponse(parsed.error, parsed.status);
  const body = parsed.data;

  const rawSlug = body.dataset_slug;
  if (!isSafeSlug(rawSlug)) return errorResponse('invalid_slug_format', 400);

  const product = getProduct(rawSlug);
  if (!product) return errorResponse('unknown_slug', 404);
  if (!isPurchasable(product)) return errorResponse('product_not_available', 404);
  if (!env.DATASET_BUCKET) return errorResponse('service_unavailable', 503);

  let grant = null;

  if ('grant_id' in body) {
    if (typeof body.grant_id !== 'string' || body.grant_id.length === 0) {
      return errorResponse('invalid_grant_id', 400);
    }
    if (!kvAvailable(env)) return errorResponse('service_unavailable', 503);
    grant = await readGrant(env, body.grant_id);
    if (!grant) return errorResponse('invalid_or_expired_grant', 403);
    if (grant.expired) return errorResponse('grant_expired', 403);
    if (grant.exhausted) return errorResponse('grant_exhausted', 403);
  } else if (body.payment_method === 'solana_spl' && typeof body.tx_signature === 'string') {
    const verified = await verifySplTransfer({
      env,
      signature: body.tx_signature,
      expectedPriceUsd: product.priceUsd,
    });
    if (!verified.ok) return errorResponse(verified.error, verified.status || 403);

    const allAccess =
      product.slug === ALL_ACCESS_SLUG ||
      product.all_access === true ||
      verified.received + 1e-9 >= Number(getProduct(ALL_ACCESS_SLUG).priceUsd);
    const coveredSlugs = allAccess ? allDatasetSlugs() : includedSlugs(product);

    if (kvAvailable(env)) {
      const kvKey = `sol:${verified.signature}`;
      const existing = await env.USED_TX_KV.get(kvKey);
      if (existing) {
        try {
          const prev = JSON.parse(existing);
          if (!prev.all_access && prev.dataset_slug !== product.slug && !allAccess) {
            return errorResponse('signature_already_redeemed', 403);
          }
        } catch {
          return errorResponse('signature_already_redeemed', 403);
        }
      } else {
        const claim = await claimReplayKey(env, kvKey, {
          dataset_slug: product.slug,
          all_access: allAccess,
          amount_usd: verified.received,
          token: verified.token,
        });
        if (!claim.won) return errorResponse('signature_already_redeemed', 409);
      }
    }

    grant = { all_access: allAccess, slugs: coveredSlugs, method: 'solana', ref: verified.signature };
  } else if (body.payment_method) {
    return errorResponse('unsupported_payment_method', 400, { supported: ['solana_spl'] });
  } else {
    return errorResponse('payment_required', 402);
  }

  // Bundle manifest: one grant can resolve every live slug in the bundle.
  if (isBundle(product) && !body.download_slug) {
    const covered = includedSlugs(product);
    const coversBundle = product.all_access === true
      ? grant?.all_access === true
      : covered.every((slug) => grantAllows(grant, slug));
    if (!coversBundle) return errorResponse('grant_does_not_cover_bundle', 403);
    const files = covered.map((slug) => {
      const item = getProduct(slug);
      return {
        slug,
        title: item?.title || slug,
        price_usd: item?.priceUsd || 0,
        endpoint: '/api/download',
        body: { dataset_slug: slug, grant_id: body.grant_id || null },
      };
    });
    await bumpDownloadCount(env, grant);
    return jsonResponse({ ok: true, bundle: product.slug, files, count: files.length });
  }

  if (body.download_slug !== undefined && !isSafeSlug(body.download_slug)) {
    return errorResponse('invalid_slug_format', 400);
  }
  const target = getProduct(body.download_slug || product.slug);
  if (!target) return errorResponse('unknown_download_slug', 404);
  if (isBundle(target)) return errorResponse('bundle_not_downloadable', 400);
  if (!grantAllows(grant, target.slug)) return errorResponse('grant_does_not_cover_slug', 403);

  const objectKey = `${target.slug}.parquet`; // never built from raw user input: target.slug came from the whitelist
  const object = await env.DATASET_BUCKET.get(objectKey);
  if (!object) return errorResponse('asset_unavailable', 404);

  await bumpDownloadCount(env, grant);

  const headers = new Headers(STREAM_HEADERS);
  headers.set('Content-Disposition', `attachment; filename="${objectKey}"`);
  headers.set('X-Content-Type-Options', 'nosniff');
  if (typeof object.size === 'number') headers.set('Content-Length', String(object.size));

  return new Response(object.body, { status: 200, headers });
}
