/**
 * POST /api/stripe/verify-session  { session_id, slug }
 * Verifies the Stripe session server-side (paid + exact amount + slug) then issues a download grant.
 */
import { getProduct, jsonResponse, priceCents, ALL_ACCESS_SLUG, allDatasetSlugs } from '../../_lib/catalog.js';
import { createGrant, kvAvailable } from '../../_lib/grants.js';

export async function onRequestPost({ request, env }) {
  if (!env.STRIPE_SECRET_KEY) return jsonResponse({ error: 'stripe_not_configured' }, 503);
  if (!kvAvailable(env)) return jsonResponse({ error: 'grant_store_unavailable' }, 503);

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ error: 'invalid_json' }, 400);
  }

  const sessionId = String(body.session_id || '').trim();
  if (!/^cs_[A-Za-z0-9_]{10,120}$/.test(sessionId)) return jsonResponse({ error: 'invalid_session_id' }, 400);

  const product = getProduct(body.slug);
  if (!product) return jsonResponse({ error: 'unknown_slug' }, 404);

  const res = await fetch(`https://api.stripe.com/v1/checkout/sessions/${encodeURIComponent(sessionId)}`, {
    headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}` },
  });
  const session = await res.json().catch(() => ({}));
  if (!res.ok) return jsonResponse({ error: 'stripe_lookup_failed', message: session?.error?.message || `HTTP ${res.status}` }, 502);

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
      return jsonResponse({ ok: true, grant_id: prev.grant_id, replay: true, method: 'stripe', slug: product.slug });
    } catch {
      return jsonResponse({ error: 'session_already_redeemed' }, 409);
    }
  }

  const allAccess = product.slug === ALL_ACCESS_SLUG;
  const grant = await createGrant(env, {
    slugs: allAccess ? allDatasetSlugs() : [product.slug],
    method: 'stripe',
    ref: sessionId,
    amountUsd: Number(product.priceUsd),
    allAccess,
  });
  if (!grant.ok) return jsonResponse({ error: 'grant_failed', message: grant.error }, grant.status || 500);

  await env.USED_TX_KV.put(replayKey, JSON.stringify({ grant_id: grant.grantId, slug: product.slug, at: new Date().toISOString() }), {
    expirationTtl: 60 * 60 * 24 * 30,
  });

  return jsonResponse({
    ok: true,
    method: 'stripe',
    slug: product.slug,
    grant_id: grant.grantId,
    all_access: allAccess,
    download_count: allAccess ? allDatasetSlugs().length : 1,
    amount_usd: Number(product.priceUsd),
  });
}
