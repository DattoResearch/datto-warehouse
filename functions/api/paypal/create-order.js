/**
 * POST /api/paypal/create-order  { slug }
 * Creates a PayPal Order v2 with the price taken from the server catalog.
 */
import { getProduct, jsonResponse, ALL_ACCESS_SLUG, allDatasetSlugs } from '../../_lib/catalog.js';
import { paypalAccessToken, paypalBase, paypalConfigured } from '../../_lib/paypal.js';

export async function onRequestPost({ request, env }) {
  if (!paypalConfigured(env)) {
    return jsonResponse({ error: 'paypal_not_configured', message: 'PayPal is not configured on this deployment.' }, 503);
  }

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ error: 'invalid_json' }, 400);
  }

  const product = getProduct(body.slug);
  if (!product) return jsonResponse({ error: 'unknown_slug' }, 404);

  const origin = new URL(request.url).origin;
  const auth = await paypalAccessToken(env);
  if (!auth.ok) return jsonResponse({ error: 'paypal_auth_failed', message: auth.error }, auth.status || 502);

  const orderRes = await fetch(`${paypalBase(env)}/v2/checkout/orders`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${auth.token}`,
      'Content-Type': 'application/json',
      'PayPal-Request-Id': `datto-${product.slug}-${Date.now()}`,
    },
    body: JSON.stringify({
      intent: 'CAPTURE',
      purchase_units: [
        {
          reference_id: product.slug,
          custom_id: product.slug,
          description: `${product.title} — Datto Data Warehouse`.slice(0, 127),
          amount: { currency_code: 'USD', value: Number(product.priceUsd).toFixed(2) },
        },
      ],
      application_context: {
        brand_name: 'Datto Data Warehouse',
        user_action: 'PAY_NOW',
        shipping_preference: 'NO_SHIPPING',
        return_url: `${origin}/checkout.html?slug=${encodeURIComponent(product.slug)}`,
        cancel_url: `${origin}/checkout.html?slug=${encodeURIComponent(product.slug)}`,
      },
    }),
  });

  const order = await orderRes.json().catch(() => ({}));
  if (!orderRes.ok || !order.id) {
    return jsonResponse({ error: 'paypal_order_failed', message: order?.message || `HTTP ${orderRes.status}` }, 502);
  }

  const approve = Array.isArray(order.links) ? order.links.find((l) => l.rel === 'approve' || l.rel === 'payer-action') : null;

  return jsonResponse({
    order_id: order.id,
    approve_url: approve?.href || null,
    amount_usd: Number(product.priceUsd),
    currency: 'USD',
    slug: product.slug,
    all_access: product.slug === ALL_ACCESS_SLUG,
    bundle_slug_count: product.slug === ALL_ACCESS_SLUG ? allDatasetSlugs().length : 0,
  });
}
