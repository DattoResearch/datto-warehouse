/**
 * POST /api/stripe/verify-session  { session_id, slug }
 * Verifies the Stripe session server-side (paid + exact amount + slug) then issues a download grant.
 */
import { getProduct, jsonResponse, priceCents, ALL_ACCESS_SLUG, allDatasetSlugs, includedSlugs, isBundle, isPurchasable } from '../../_lib/catalog.js';
import { fireAndForget, sendOrderReceipt } from '../../_lib/email_brevo.js';
import { createGrant, kvAvailable } from '../../_lib/grants.js';
import { SESSION_ID_RE, errorResponse, isSafeSlug, readJsonBody } from '../../_lib/security.js';

export async function onRequestPost({ request, env, ctx }) {
  if (!env.STRIPE_SECRET_KEY) return jsonResponse({ error: 'stripe_not_configured' }, 503);
  if (!kvAvailable(env)) return jsonResponse({ error: 'grant_store_unavailable' }, 503);

  const parsed = await readJsonBody(request);
  if (!parsed.ok) return errorResponse(parsed.error, parsed.status);

  const sessionId = typeof parsed.data.session_id === 'string' ? parsed.data.session_id.trim() : '';
  if (!SESSION_ID_RE.test(sessionId)) return errorResponse('invalid_session_id', 400);
  if (!isSafeSlug(parsed.data.slug)) return errorResponse('invalid_slug_format', 400);

  const product = getProduct(parsed.data.slug);
  if (!product) return errorResponse('unknown_slug', 404);
  if (!isPurchasable(product)) return errorResponse('product_not_available', 404);

  const res = await fetch(`https://api.stripe.com/v1/checkout/sessions/${encodeURIComponent(sessionId)}`, {
    headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}` },
  });
  const session = await res.json().catch(() => ({}));
  if (!res.ok) return errorResponse('stripe_unavailable', 502);

  if (session.payment_status !== 'paid') {
    return jsonResponse({ error: 'session_not_paid', payment_status: session.payment_status || null }, 402);
  }
  if (Number(session.amount_total) !== priceCents(product)) {
    return jsonResponse({ error: 'amount_mismatch', expected: priceCents(product), received: session.amount_total ?? null }, 409);
  }
  const metaSlug = session?.metadata?.slug || session?.client_reference_id || '';
  if (metaSlug !== product.slug) {
    return jsonResponse({ error: 'slug_mismatch', expected: product.slug, received: metaSlug || null }, 409);
  }

  const replayKey = `stripe:${sessionId}`;
  const existing = await env.USED_TX_KV.get(replayKey);
  if (existing) {
    try {
      const prev = JSON.parse(existing);
      if (prev.slug !== product.slug) return errorResponse('session_already_redeemed', 409);
      return jsonResponse({ ok: true, grant_id: prev.grant_id, replay: true, method: 'stripe', slug: product.slug });
    } catch {
      return errorResponse('session_already_redeemed', 409);
    }
  }

  const allAccess = product.slug === ALL_ACCESS_SLUG || product.all_access === true;
  const coveredSlugs = allAccess ? allDatasetSlugs() : includedSlugs(product);
  const grant = await createGrant(env, {
    slugs: coveredSlugs,
    method: 'stripe',
    ref: sessionId,
    amountUsd: Number(product.priceUsd),
    allAccess,
    maxDownloads: Math.max(12, coveredSlugs.length),
  });
  if (!grant.ok) return jsonResponse({ error: 'grant_failed', message: grant.error }, grant.status || 500);

  await env.USED_TX_KV.put(replayKey, JSON.stringify({ grant_id: grant.grantId, slug: product.slug, at: new Date().toISOString() }), {
    expirationTtl: 60 * 60 * 24 * 30,
  });

  fireAndForget(
    ctx,
    sendOrderReceipt(env, {
      to: session?.customer_details?.email || session?.customer_email || '',
      toName: session?.customer_details?.name || '',
      product,
      grantId: grant.grantId,
      origin: new URL(request.url).origin,
      method: 'stripe',
    })
  );

  return jsonResponse({
    ok: true,
    method: 'stripe',
    slug: product.slug,
    grant_id: grant.grantId,
    all_access: allAccess,
    bundle: isBundle(product),
    bundle_slug_count: isBundle(product) ? coveredSlugs.length : 0,
    download_count: coveredSlugs.length,
    amount_usd: Number(product.priceUsd),
  });
}
