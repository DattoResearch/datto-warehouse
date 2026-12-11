/**
 * POST /api/paypal/capture-order  { order_id, slug }
 *
 * Captures a PayPal order and only then issues a download grant. Everything that decides
 * money or entitlement is read back from PayPal's own capture response — never from the client.
 */
import { ALL_ACCESS_SLUG, allDatasetSlugs, getProduct, includedSlugs, isBundle, isPurchasable, jsonResponse } from '../../_lib/catalog.js';
import { fireAndForget, sendOrderReceipt } from '../../_lib/email_brevo.js';
import { createGrant, kvAvailable } from '../../_lib/grants.js';
import { amountMatches, paypalAccessToken, paypalBase, paypalConfigured } from '../../_lib/paypal.js';
import { ORDER_ID_RE, errorResponse, isSafeSlug, readJsonBody } from '../../_lib/security.js';

export async function onRequestPost({ request, env, ctx }) {
  if (!paypalConfigured(env)) return errorResponse('paypal_not_configured', 503);
  if (!kvAvailable(env)) return errorResponse('service_unavailable', 503);

  const parsed = await readJsonBody(request);
  if (!parsed.ok) return errorResponse(parsed.error, parsed.status);

  const { order_id: rawOrderId, slug: rawSlug } = parsed.data;
  if (typeof rawOrderId !== 'string' || !ORDER_ID_RE.test(rawOrderId)) return errorResponse('invalid_order_id', 400);
  if (!isSafeSlug(rawSlug)) return errorResponse('invalid_slug_format', 400);

  const product = getProduct(rawSlug);
  if (!product) return errorResponse('unknown_slug', 404);
  if (!isPurchasable(product)) return errorResponse('product_not_available', 404);

  const auth = await paypalAccessToken(env);
  if (!auth.ok) return errorResponse('paypal_unavailable', auth.status || 502);

  const res = await fetch(`${paypalBase(env)}/v2/checkout/orders/${encodeURIComponent(rawOrderId)}/capture`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${auth.token}`, 'Content-Type': 'application/json' },
    body: '{}',
  });
  const payload = await res.json().catch(() => ({}));

  if (!res.ok) {
    const issue = String(payload?.details?.[0]?.issue || payload?.name || '');
    if (res.status === 422) return errorResponse('order_not_approved', 409);
    if (issue === 'INVALID_RESOURCE_ID') return errorResponse('order_not_found', 404);
    if (res.status === 401 || res.status === 403) return errorResponse('paypal_auth_failed', 502);
    return errorResponse('capture_failed', 502);
  }
  if (payload.status !== 'COMPLETED') return errorResponse('order_not_completed', 402);

  const unit = payload?.purchase_units?.[0] || {};
  const capture = unit?.payments?.captures?.[0] || {};
  const amount = capture.amount || unit.amount || {};

  if (capture.status !== 'COMPLETED') return errorResponse('capture_not_completed', 402);
  if (String(amount.currency_code || '').toUpperCase() !== 'USD') return errorResponse('currency_mismatch', 409);
  if (!amountMatches(amount.value, product.priceUsd)) return errorResponse('amount_mismatch', 409);

  // The order must have been created for this exact slug — blocks $79 order -> $199 bundle escalation.
  const orderSlug = String(unit.custom_id || unit.reference_id || '');
  if (orderSlug !== product.slug) return errorResponse('slug_mismatch', 409);

  const replayKey = `pp:${rawOrderId}`;
  const existing = await env.USED_TX_KV.get(replayKey);
  if (existing) {
    try {
      const prev = JSON.parse(existing);
      if (prev.slug !== product.slug) return errorResponse('order_already_redeemed', 409);
      return jsonResponse({ ok: true, grant_id: prev.grant_id, replay: true, method: 'paypal', slug: product.slug });
    } catch {
      return errorResponse('order_already_redeemed', 409);
    }
  }

  const allAccess = product.slug === ALL_ACCESS_SLUG || product.all_access === true;
  const coveredSlugs = allAccess ? allDatasetSlugs() : includedSlugs(product);
  const grant = await createGrant(env, {
    slugs: coveredSlugs,
    method: 'paypal',
    ref: rawOrderId,
    amountUsd: Number(product.priceUsd),
    allAccess,
    maxDownloads: Math.max(12, coveredSlugs.length),
  });
  if (!grant.ok) return errorResponse('grant_failed', 503);

  await env.USED_TX_KV.put(
    replayKey,
    JSON.stringify({ grant_id: grant.grantId, slug: product.slug, at: new Date().toISOString() }),
    { expirationTtl: 60 * 60 * 24 * 30 }
  );

  // Receipt is best-effort: a Brevo outage must never delay or fail the unlock.
  fireAndForget(
    ctx,
    sendOrderReceipt(env, {
      to: payload?.payer?.email_address || '',
      toName: [payload?.payer?.name?.given_name, payload?.payer?.name?.surname].filter(Boolean).join(' '),
      product,
      grantId: grant.grantId,
      origin: new URL(request.url).origin,
      method: 'paypal',
    })
  );

  return jsonResponse({
    ok: true,
    method: 'paypal',
    slug: product.slug,
    grant_id: grant.grantId,
    all_access: allAccess,
    bundle: isBundle(product),
    bundle_slug_count: isBundle(product) ? coveredSlugs.length : 0,
    download_count: coveredSlugs.length,
    amount_usd: Number(product.priceUsd),
  });
}
