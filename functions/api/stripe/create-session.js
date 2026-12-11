/**
 * POST /api/stripe/create-session  { slug }
 * Dynamic Stripe Checkout Session using price_data from the server catalog.
 */
import { getProduct, jsonResponse, priceCents, isBundle, isPurchasable } from '../../_lib/catalog.js';
import { errorResponse, isSafeSlug, readJsonBody } from '../../_lib/security.js';

export async function onRequestPost({ request, env }) {
  if (!env.STRIPE_SECRET_KEY) {
    return jsonResponse(
      {
        error: 'stripe_not_configured',
        message: 'Stripe is not enabled on this deployment. Use PayPal (card) or instant Solana USDC/USDT.',
      },
      503
    );
  }

  const parsed = await readJsonBody(request);
  if (!parsed.ok) return errorResponse(parsed.error, parsed.status);
  if (!isSafeSlug(parsed.data.slug)) return errorResponse('invalid_slug_format', 400);

  const product = getProduct(parsed.data.slug);
  if (!product) return errorResponse('unknown_slug', 404);
  if (!isPurchasable(product)) return errorResponse('product_not_available', 404);

  const origin = new URL(request.url).origin;
  const form = new URLSearchParams();
  form.set('mode', 'payment');
  form.set('success_url', `${origin}/checkout.html?slug=${encodeURIComponent(product.slug)}&stripe_session_id={CHECKOUT_SESSION_ID}`);
  form.set('cancel_url', `${origin}/checkout.html?slug=${encodeURIComponent(product.slug)}`);
  form.set('client_reference_id', product.slug);
  form.set('line_items[0][quantity]', '1');
  form.set('line_items[0][price_data][currency]', 'usd');
  form.set('line_items[0][price_data][unit_amount]', String(priceCents(product)));
  form.set('line_items[0][price_data][product_data][name]', `${product.title} — Datto`.slice(0, 120));
  form.set('metadata[slug]', product.slug);

  const res = await fetch('https://api.stripe.com/v1/checkout/sessions', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`,
      'Content-Type': 'application/x-www-form-urlencoded',
    },
    body: form.toString(),
  });
  const session = await res.json().catch(() => ({}));
  if (!res.ok || !session.url) return errorResponse('stripe_session_failed', 502);

  return jsonResponse({
    session_id: session.id,
    url: session.url,
    slug: product.slug,
    amount_usd: Number(product.priceUsd),
    currency: 'USD',
    bundle: isBundle(product),
  });
}
