/**
 * Shared security primitives: strict input validation, CORS allow-list,
 * KV rate limiting, safe error shape, constant-time comparison.
 *
 * Nothing here ever echoes an upstream payload: clients only get a code + short message.
 */

export const BODY_LIMIT_BYTES = 16 * 1024; // 16 KB is plenty for every legitimate request

export const SLUG_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
export const ORDER_ID_RE = /^[A-Za-z0-9-]{6,40}$/;
export const SESSION_ID_RE = /^cs_[A-Za-z0-9_]{10,120}$/;
export const SIGNATURE_RE = /^[1-9A-HJ-NP-Za-km-z]{64,88}$/;
export const REFERENCE_RE = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;
export const GRANT_ID_RE = /^[a-f0-9]{48,96}$/;

export const ALLOWED_METHODS = Object.freeze({
  '/api/download': ['POST'],
  '/api/payment-config': ['GET'],
  '/api/check-solana-ref': ['GET'],
  '/api/request-dataset': ['POST'],
  '/api/paypal/create-order': ['POST'],
  '/api/paypal/capture-order': ['POST'],
  '/api/stripe/create-session': ['POST'],
  '/api/stripe/verify-session': ['POST'],
  '/api/solana/verify-payment': ['POST'],
});

export const RATE_LIMITS = Object.freeze({
  '/api/paypal/create-order': { limit: 20, windowSeconds: 60 },
  '/api/paypal/capture-order': { limit: 20, windowSeconds: 60 },
  '/api/solana/verify-payment': { limit: 20, windowSeconds: 60 },
  '/api/download': { limit: 30, windowSeconds: 60 },
  '/api/check-solana-ref': { limit: 60, windowSeconds: 60 },
});

export function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
}

/** Client-safe error: a stable code plus an optional short message. Never a stack, URL or upstream body. */
export function errorResponse(error, status = 400, extra = {}) {
  return jsonResponse({ error, ...extra }, status);
}

export function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

/** Reject payloads that try to pollute prototypes. */
export function hasProtoPollution(value, depth = 0) {
  if (depth > 6 || value === null || typeof value !== 'object') return false;
  for (const key of Object.keys(value)) {
    if (key === '__proto__' || key === 'constructor' || key === 'prototype') return true;
    if (hasProtoPollution(value[key], depth + 1)) return true;
  }
  return false;
}

/** Strict slug check: anything with dots, slashes, percent-encoding or control chars is invalid. */
export function isSafeSlug(raw) {
  return typeof raw === 'string' && SLUG_RE.test(raw);
}

export function allowedOrigins(originUrl) {
  const list = new Set([originUrl.origin]);
  return (origin) => {
    if (!origin) return true; // same-origin navigations and server-to-server calls
    if (list.has(origin)) return true;
    try {
      const u = new URL(origin);
      const local = u.hostname === 'localhost' || u.hostname === '127.0.0.1' || u.hostname === '[::1]';
      if (local && (u.protocol === 'http:' || u.protocol === 'https:')) return true;
      if (u.hostname.endsWith('.datto-warehouse.pages.dev') && u.protocol === 'https:') return true;
    } catch {
      return false;
    }
    return false;
  };
}

export function corsHeaders(origin, allowOrigin) {
  const headers = new Headers();
  headers.set('Vary', 'Origin');
  headers.set('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  headers.set('Access-Control-Allow-Headers', 'Content-Type');
  headers.set('Access-Control-Max-Age', '600');
  if (origin && allowOrigin(origin)) headers.set('Access-Control-Allow-Origin', origin);
  return headers;
}

const RL_PREFIX = 'rl:';

/**
 * Per-isolate counter. KV reads are eventually consistent, so a KV-only counter lets a
 * burst slip through; this in-memory window is authoritative inside the isolate and the
 * KV counter adds cross-isolate pressure.
 */
const localWindows = new Map();
const LOCAL_MAX_KEYS = 5000;

function localTick(route, rule, ip) {
  const now = Date.now();
  const windowMs = rule.windowSeconds * 1000;
  const key = `${route}|${ip}`;
  const entry = localWindows.get(key);
  if (!entry || entry.resetAt <= now) {
    if (localWindows.size > LOCAL_MAX_KEYS) localWindows.clear();
    localWindows.set(key, { count: 1, resetAt: now + windowMs });
    return 1;
  }
  entry.count += 1;
  return entry.count;
}

/** Fixed-window limiter. Returns { allowed, remaining, retryAfter }. */
export async function checkRateLimit(env, route, ip) {
  const rule = RATE_LIMITS[route];
  if (!rule || !ip) return { allowed: true, remaining: rule?.limit ?? null, retryAfter: 0 };

  const localCount = localTick(route, rule, ip);
  const windowIndex = Math.floor(Date.now() / 1000 / rule.windowSeconds);
  const key = `${RL_PREFIX}${route}:${ip}:${windowIndex}`;

  let kvCount = 0;
  if (env?.USED_TX_KV) {
    try {
      kvCount = Number((await env.USED_TX_KV.get(key)) || 0);
    } catch {
      kvCount = 0;
    }
  }

  const effective = Math.max(localCount, kvCount);
  if (effective > rule.limit) {
    return { allowed: false, remaining: 0, retryAfter: rule.windowSeconds };
  }

  if (env?.USED_TX_KV) {
    try {
      await env.USED_TX_KV.put(key, String(kvCount + 1), { expirationTtl: Math.max(60, rule.windowSeconds * 2) });
    } catch {
      /* a KV hiccup must never block a legitimate buyer */
    }
  }
  return { allowed: true, remaining: Math.max(0, rule.limit - effective), retryAfter: 0 };
}

/** Constant-time string comparison (length-independent timing for equal-length inputs). */
export function timingSafeEqual(a, b) {
  const left = String(a ?? '');
  const right = String(b ?? '');
  const len = Math.max(left.length, right.length);
  let diff = left.length ^ right.length;
  for (let i = 0; i < len; i += 1) {
    diff |= (left.charCodeAt(i) || 0) ^ (right.charCodeAt(i) || 0);
  }
  return diff === 0;
}

/**
 * Parse a JSON body with hard limits. Returns { ok, data } or { ok:false, status, error }.
 * Never throws, never returns the parser message.
 */
export async function readJsonBody(request, limit = BODY_LIMIT_BYTES) {
  const declared = Number(request.headers.get('content-length') || 0);
  if (declared && declared > limit) return { ok: false, status: 413, error: 'payload_too_large' };

  const text = await request.text().catch(() => null);
  if (text === null) return { ok: false, status: 400, error: 'invalid_body' };
  if (text.length > limit) return { ok: false, status: 413, error: 'payload_too_large' };

  let data;
  try {
    data = JSON.parse(text || '{}');
  } catch {
    return { ok: false, status: 400, error: 'invalid_json' };
  }
  if (!isPlainObject(data)) return { ok: false, status: 400, error: 'invalid_json_shape' };
  if (hasProtoPollution(data)) return { ok: false, status: 400, error: 'prototype_pollution_blocked' };
  return { ok: true, data };
}
