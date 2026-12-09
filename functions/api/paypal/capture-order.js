/**
 * POST /api/paypal/capture-order  { order_id, slug }
 * Captures the PayPal order, verifies money + custom_id server-side, then issues a download grant.
 */
import { getProduct, jsonResponse, ALL_ACCESS_SLUG, allDatasetSlugs } from '../../_lib/catalog.js';
import { amountMatches, paypalAccessToken, paypalBase, paypalConfigured } from '../../_lib/paypal.js';
import { createGrant, kvAvailable } from '../../_lib/grants.js';

export async function onRequestPost({ request, env }) {
  if (!paypalConfigured(env)) return jsonResponse({ error: 'paypal_not_configured' }, 503);
  if (!kvAvailable(env)) return jsonResponse({ error: 'grant_store_unavailable' }, 503);

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ error: 'invalid_json' }, 400);
  }

  const orderId = String(body.order_id || '').trim();
  if (!/^[A-Za-z0-9-]{6,40}$/.test(orderId)) return jsonResponse({ error: 'invalid_order_id' }, 400);

  const product = getProduct(body.slug);
  if (!product) return jsonResponse({ error: 'unknown_slug' }, 404);

  const auth = await paypalAccessToken(env);
  if (!auth.ok) return jsonResponse({ error: 'paypal_auth_failed', message: auth.error }, auth.status || 502);

  const res = await fetch(`${paypalBase(env)}/v2/checkout/orders/${encodeURIComponent(orderId)}/capture`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${auth.token}`, 'Content-Type': 'application/json' },
    body: '{}',
  });
  const payload = await res.json().catch(() => ({}));

  if (!res.ok) {
    const issue = payload?.details?.[0]?.issue || payload?.name || `HTTP ${res.status}`;
    // 422 = order exists but is not approved yet; 404/INVALID_RESOURCE_ID = no such order.
    const mapped = res.status === 422 ? 409 : issue === 'INVALID_RESOURCE_ID' ? 404 : 502;
    return jsonResponse({ error: 'capture_failed', message: issue }, mapped);
  }
  if (payload.status !== 'COMPLETED') {
    return jsonResponse({ error: 'order_not_completed', status: payload.status || null }, 402);
  }

  const unit = payload?.purchase_units?.[0] || {};
  const capture = unit?.payments?.captures?.[0] || {};
  const captureStatus = capture.status || '';
  const amount = capture.amount || unit.amount || {};

  if (captureStatus !== 'COMPLETED') {
    return jsonResponse({ error: 'capture_not_completed', status: captureStatus || null }, 402);
  }
  if (String(amount.currency_code || '').toUpperCase() !== 'USD' || !amountMatches(amount.value, product.priceUsd)) {
    return jsonResponse(
      { error: 'amount_mismatch', expected: product.priceUsd, received: amount.value || null },
      409
    );
  }
  const customId = unit.custom_id || unit.reference_id || '';
  if (customId !== product.slug) {
    return jsonResponse({ error: 'slug_mismatch', expected: product.slug, received: customId || null }, 409);
  }

  const replayKey = `paypal:${orderId}`;
  const existing = await env.USED_TX_KV.get(replayKey);
  if (existing) {
    try {
      const prev = JSON.parse(existing);
      return jsonResponse({ ok: true, grant_id: prev.grant_id, replay: true, method: 'paypal', slug: product.slug });
    } catch {
      return jsonResponse({ error: 'order_already_redeemed' }, 409);
    }
  }

  const allAccess = product.slug === ALL_ACCESS_SLUG;
  const grant = await createGrant(env, {
    slugs: allAccess ? allDatasetSlugs() : [product.slug],
    method: 'paypal',
    ref: orderId,
    amountUsd: Number(product.priceUsd),
    allAccess,
  });
  if (!grant.ok) return jsonResponse({ error: 'grant_failed', message: grant.error }, grant.status || 500);

  await env.USED_TX_KV.put(replayKey, JSON.stringify({ grant_id: grant.grantId, slug: product.slug, at: new Date().toISOString() }), {
    expirationTtl: 60 * 60 * 24 * 30,
  });

  return jsonResponse({
    ok: true,
    method: 'paypal',
    slug: product.slug,
    grant_id: grant.grantId,
    all_access: allAccess,
    download_count: allAccess ? allDatasetSlugs().length : 1,
    amount_usd: Number(product.priceUsd),
  });
}
