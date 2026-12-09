/**
 * PayPal Orders v2 helpers (REST, server-side only).
 */

export function paypalBase(env) {
  const mode = String(env.PAYPAL_MODE || 'live').toLowerCase();
  return mode === 'sandbox' ? 'https://api-m.sandbox.paypal.com' : 'https://api-m.paypal.com';
}

export function paypalConfigured(env) {
  return Boolean(env.PAYPAL_CLIENT_ID && env.PAYPAL_SECRET);
}

export async function paypalAccessToken(env) {
  if (!paypalConfigured(env)) {
    return { ok: false, status: 503, error: 'PayPal is not configured (PAYPAL_CLIENT_ID / PAYPAL_SECRET missing).' };
  }
  const basic = btoa(`${env.PAYPAL_CLIENT_ID}:${env.PAYPAL_SECRET}`);
  const res = await fetch(`${paypalBase(env)}/v1/oauth2/token`, {
    method: 'POST',
    headers: {
      Authorization: `Basic ${basic}`,
      'Content-Type': 'application/x-www-form-urlencoded',
    },
    body: 'grant_type=client_credentials',
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok || !json.access_token) {
    return { ok: false, status: 502, error: `PayPal OAuth failed (${res.status}).`, detail: json };
  }
  return { ok: true, token: json.access_token };
}

export function amountMatches(actualValue, expectedUsd) {
  const actual = Number(actualValue);
  if (!Number.isFinite(actual)) return false;
  return Math.abs(actual - Number(expectedUsd)) < 0.005;
}
