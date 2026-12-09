/**
 * Download grants — the ONLY thing /api/download accepts as proof of payment.
 *
 * - 256-bit random id (crypto.getRandomValues, 32 bytes -> 64 hex chars)
 * - 7 day TTL in KV
 * - download quota per grant (default 12) so a leaked link cannot be farmed
 */

import { GRANT_ID_RE } from './security.js';

export const GRANT_TTL_SECONDS = 7 * 24 * 60 * 60;
export const GRANT_MAX_DOWNLOADS = 12;
const GRANT_PREFIX = 'grant:';

export function kvAvailable(env) {
  return Boolean(env && env.USED_TX_KV && typeof env.USED_TX_KV.get === 'function');
}

function randomGrantId() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  let out = '';
  for (const b of bytes) out += b.toString(16).padStart(2, '0');
  return out; // 64 hex chars = 256 bits
}

export async function createGrant(
  env,
  { slugs, method, ref, amountUsd, currency = 'USD', allAccess = false, maxDownloads = GRANT_MAX_DOWNLOADS }
) {
  if (!kvAvailable(env)) return { ok: false, status: 503, error: 'grant_store_unavailable' };

  const grantId = randomGrantId();
  const now = Date.now();
  const payload = {
    slugs: Array.isArray(slugs) ? slugs.slice(0, 40) : [],
    all_access: Boolean(allAccess),
    method,
    ref: String(ref || '').slice(0, 128),
    amount_usd: Number(amountUsd || 0),
    currency,
    created_at: new Date(now).toISOString(),
    expires_at: new Date(now + GRANT_TTL_SECONDS * 1000).toISOString(),
    downloads: 0,
    max_downloads: Math.max(1, Math.min(50, Number(maxDownloads) || GRANT_MAX_DOWNLOADS)),
  };

  await env.USED_TX_KV.put(GRANT_PREFIX + grantId, JSON.stringify(payload), {
    expirationTtl: GRANT_TTL_SECONDS,
  });
  return { ok: true, grantId, grant: payload };
}

export async function readGrant(env, grantId) {
  if (!kvAvailable(env)) return null;
  const id = String(grantId || '');
  if (!GRANT_ID_RE.test(id)) return null;

  const raw = await env.USED_TX_KV.get(GRANT_PREFIX + id);
  if (!raw) return null;
  try {
    const data = JSON.parse(raw);
    const downloads = Number(data.downloads || 0);
    const max = Number(data.max_downloads || GRANT_MAX_DOWNLOADS);
    const expired = data.expires_at ? Date.parse(data.expires_at) < Date.now() : false;
    return { grantId: id, ...data, downloads, max_downloads: max, exhausted: downloads >= max, expired };
  } catch {
    return null;
  }
}

export async function bumpDownloadCount(env, grant) {
  if (!kvAvailable(env) || !grant) return;
  const next = { ...grant, downloads: Number(grant.downloads || 0) + 1 };
  delete next.grantId;
  delete next.exhausted;
  delete next.expired;
  await env.USED_TX_KV.put(GRANT_PREFIX + grant.grantId, JSON.stringify(next), {
    expirationTtl: GRANT_TTL_SECONDS,
  });
}

/**
 * Race-safe single-use claim for a replay key (payment proof).
 * Cloudflare KV has no compare-and-set, so we write-then-read: the writer whose token
 * survives the read owns the claim; everyone else sees a foreign token and must back off.
 */
export async function claimReplayKey(env, key, payload = {}, ttlSeconds = 60 * 60 * 24 * 30) {
  if (!kvAvailable(env)) return { won: true, token: null };
  const token = randomGrantId().slice(0, 32);
  const record = { ...payload, claim: token, claimed_at: new Date().toISOString() };
  await env.USED_TX_KV.put(key, JSON.stringify(record), { expirationTtl: ttlSeconds });
  const raw = await env.USED_TX_KV.get(key);
  try {
    const current = JSON.parse(raw);
    return { won: current.claim === token, token, record: current };
  } catch {
    return { won: false, token, record: null };
  }
}

export function grantAllows(grant, slug) {
  if (!grant || grant.expired || grant.exhausted) return false;
  if (grant.all_access === true) return true;
  return Array.isArray(grant.slugs) && grant.slugs.includes(slug);
}
