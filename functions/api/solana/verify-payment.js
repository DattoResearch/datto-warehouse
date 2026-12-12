/**
 * POST /api/solana/verify-payment  { signature, slug }
 * Verifies the on-chain SPL transfer, then issues a download grant (anti-replay via KV).
 */
import { getProduct, jsonResponse, ALL_ACCESS_SLUG, allDatasetSlugs, includedSlugs, isBundle, isPurchasable } from '../../_lib/catalog.js';
import { verifySplTransfer } from '../../_lib/solana.js';
import { claimReplayKey, createGrant, kvAvailable } from '../../_lib/grants.js';
import { fireAndForget, sendOrderReceipt } from '../../_lib/email_brevo.js';
import { SIGNATURE_RE, errorResponse, isSafeSlug, readJsonBody } from '../../_lib/security.js';

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export async function onRequestPost({ request, env, ctx }) {
  if (!kvAvailable(env)) return errorResponse('service_unavailable', 503);

  const parsed = await readJsonBody(request);
  if (!parsed.ok) return errorResponse(parsed.error, parsed.status);

  const rawSlug = parsed.data.slug;
  if (!isSafeSlug(rawSlug)) return errorResponse('invalid_slug_format', 400);
  const signature = typeof parsed.data.signature === 'string' ? parsed.data.signature.trim() : '';
  if (!SIGNATURE_RE.test(signature)) return errorResponse('invalid_signature', 400);

  const product = getProduct(rawSlug);
  if (!product) return errorResponse('unknown_slug', 404);
  if (!isPurchasable(product)) return errorResponse('product_not_available', 404);

  const verified = await verifySplTransfer({ env, signature, expectedPriceUsd: product.priceUsd });
  if (!verified.ok) return errorResponse(verified.error, verified.status || 403);

  const sig = verified.signature;
  const replayKey = `sol:${sig}`;
  const existing = await env.USED_TX_KV.get(replayKey);
  if (existing) {
    try {
      const prev = JSON.parse(existing);
      if (prev.all_access === true || prev.dataset_slug === product.slug) {
        return jsonResponse({ ok: true, grant_id: prev.grant_id, replay: true, method: 'solana', slug: product.slug });
      }
      return errorResponse('signature_already_redeemed', 409);
    } catch {
      return errorResponse('signature_already_redeemed', 409);
    }
  }

  // A transfer worth at least the All-Access price unlocks every dataset.
  const worthBundle = verified.received + 1e-9 >= Number(getProduct(ALL_ACCESS_SLUG).priceUsd);
  const allAccess = product.slug === ALL_ACCESS_SLUG || product.all_access === true || worthBundle;
  const coveredSlugs = allAccess ? allDatasetSlugs() : includedSlugs(product);

  // Atomic single-use claim: only one concurrent request may turn this signature into a grant.
  const claim = await claimReplayKey(env, replayKey, {
    dataset_slug: product.slug,
    all_access: allAccess,
    amount_usd: verified.received,
    token: verified.token,
  });
  if (!claim.won) return errorResponse('signature_already_redeemed', 409);

  const grant = await createGrant(env, {
    slugs: coveredSlugs,
    method: 'solana',
    ref: sig,
    amountUsd: verified.received,
    currency: verified.token || 'USDC',
    allAccess,
    maxDownloads: Math.max(12, coveredSlugs.length),
  });
  if (!grant.ok) return errorResponse('grant_failed', 503);

  await env.USED_TX_KV.put(
    replayKey,
    JSON.stringify({
      ...claim.record,
      grant_id: grant.grantId,
      dataset_slug: product.slug,
      all_access: allAccess,
      amount_usd: verified.received,
      token: verified.token,
    }),
    { expirationTtl: 60 * 60 * 24 * 30 }
  );

  // Receipt is best-effort and optional: Solana carries no email, so only a
  // strictly validated client-supplied address is used. Never blocks the grant.
  const receiptEmail = typeof parsed.data.email === 'string' ? parsed.data.email.trim().slice(0, 254) : '';
  if (EMAIL_RE.test(receiptEmail)) {
    fireAndForget(
      ctx,
      sendOrderReceipt(env, {
        to: receiptEmail,
        product,
        grantId: grant.grantId,
        origin: new URL(request.url).origin,
        method: 'solana',
      })
    );
  }

  return jsonResponse({
    ok: true,
    method: 'solana',
    slug: product.slug,
    grant_id: grant.grantId,
    all_access: allAccess,
    received: verified.received,
    token: verified.token,
    signature: sig,
    bundle: isBundle(product),
    bundle_slug_count: isBundle(product) ? coveredSlugs.length : 0,
    download_count: coveredSlugs.length,
  });
}
