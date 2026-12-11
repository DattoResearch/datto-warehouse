/**
 * POST /api/paypal/create-order  { slug }
 * Creates a PayPal Order v2 with the price taken from the server catalog.
 */
import { getProduct, jsonResponse, ALL_ACCESS_SLUG, includedSlugs, isBundle, isPurchasable } from '../../_lib/catalog.js';
import { paypalAccessToken, paypalBase, paypalConfigured } from '../../_lib/paypal.js';
import { errorResponse, isSafeSlug, readJsonBody } from '../../_lib/security.js';

export async function onRequestPost({ request, env }) {
  if (!paypalConfigured(env)) return errorResponse('paypal_not_configured', 503);

  const parsed = await readJsonBody(request);
  if (!parsed.ok) return errorResponse(parsed.error, parsed.status);

  const rawSlug = parsed.data.slug;
  if (!isSafeSlug(rawSlug)) return errorResponse('invalid_slug_format', 400);

  const product = getProduct(rawSlug);
  if (!product) return errorResponse('unknown_slug', 404);
  if (!isPurchasable(product)) return errorResponse('product_not_available', 404);

  const origin = new URL(request.url).origin;
  const auth = await paypalAccessToken(env);
  if (!auth.ok) return errorResponse('paypal_unavailable', 502);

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
  if (!orderRes.ok || !order.id) return errorResponse('paypal_order_failed', 502);

  const approve = Array.isArray(order.links) ? order.links.find((l) => l.rel === 'approve' || l.rel === 'payer-action') : null;

  return jsonResponse({
    order_id: order.id,
    approve_url: approve?.href || null,
    amount_usd: Number(product.priceUsd),
    currency: 'USD',
    slug: product.slug,
    all_access: product.slug === ALL_ACCESS_SLUG,
    bundle: isBundle(product),
    bundle_slug_count: isBundle(product) ? includedSlugs(product).length : 0,
  });
}
