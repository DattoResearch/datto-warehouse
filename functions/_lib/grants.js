/**
 * Download grants: a short-lived, unguessable token issued ONLY after a payment rail
 * verifies the money server-side. /api/download never trusts a bare slug.
 */

export const GRANT_TTL_SECONDS = 7 * 24 * 60 * 60;
const GRANT_PREFIX = 'grant:';

export function kvAvailable(env) {
  return Boolean(env && env.USED_TX_KV && typeof env.USED_TX_KV.get === 'function');
}

export async function createGrant(env, { slugs, method, ref, amountUsd, currency = 'USD', allAccess = false }) {
  if (!kvAvailable(env)) return { ok: false, status: 503, error: 'Grant store (USED_TX_KV) is not bound.' };
  const grantId = (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`).replace(/-/g, '').slice(0, 40);
  const payload = {
    slugs: Array.isArray(slugs) ? slugs.slice(0, 40) : [],
    all_access: Boolean(allAccess),
    method,
    ref: String(ref || ''),
    amount_usd: Number(amountUsd || 0),
    currency,
    created_at: new Date().toISOString(),
    downloads: 0,
  };
  await env.USED_TX_KV.put(GRANT_PREFIX + grantId, JSON.stringify(payload), { expirationTtl: GRANT_TTL_SECONDS });
  return { ok: true, grantId, grant: payload };
}

export async function readGrant(env, grantId) {
  if (!kvAvailable(env)) return null;
  const id = String(grantId || '').replace(/[^a-zA-Z0-9]/g, '').slice(0, 40);
  if (!id) return null;
  const raw = await env.USED_TX_KV.get(GRANT_PREFIX + id);
  if (!raw) return null;
  try {
    return { grantId: id, ...JSON.parse(raw) };
  } catch {
    return null;
  }
}

export async function bumpDownloadCount(env, grant) {
  if (!kvAvailable(env) || !grant) return;
  const next = { ...grant, downloads: Number(grant.downloads || 0) + 1 };
  delete next.grantId;
  await env.USED_TX_KV.put(GRANT_PREFIX + grant.grantId, JSON.stringify(next), { expirationTtl: GRANT_TTL_SECONDS });
}

export function grantAllows(grant, slug) {
  if (!grant) return false;
  if (grant.all_access === true) return true;
  return Array.isArray(grant.slugs) && grant.slugs.includes(slug);
}
