/**
 * Global Pages Function middleware: security headers, strict CORS, method allow-list,
 * body size/shape guard and per-IP rate limiting for /api/*.
 *
 * Runs for every request; static assets just get the security headers added.
 */
import {
  ALLOWED_METHODS,
  BODY_LIMIT_BYTES,
  allowedOrigins,
  checkRateLimit,
  corsHeaders,
  errorResponse,
  hasProtoPollution,
} from './_lib/security.js';

const SECURITY_HEADERS = {
  'Strict-Transport-Security': 'max-age=31536000; includeSubDomains; preload',
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Cross-Origin-Opener-Policy': 'same-origin-allow-popups',
  'Cross-Origin-Resource-Policy': 'same-site',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=(self "https://www.paypal.com" "https://www.sandbox.paypal.com")',
  'X-Permitted-Cross-Domain-Policies': 'none',
};

const CSP = [
  "default-src 'self'",
  "script-src 'self' https://cdn.tailwindcss.com https://unpkg.com https://cdnjs.cloudflare.com https://www.paypal.com https://www.sandbox.paypal.com https://www.paypalobjects.com",
  "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.tailwindcss.com",
  "font-src 'self' https://fonts.gstatic.com data:",
  "img-src 'self' data: blob: https://www.paypalobjects.com https://www.paypal.com https://huggingface.co",
  "connect-src 'self' https://www.paypal.com https://www.sandbox.paypal.com https://www.paypalobjects.com https://solana-rpc.publicnode.com https://api.mainnet-beta.solana.com",
  "frame-src https://www.paypal.com https://www.sandbox.paypal.com",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self' https://www.paypal.com https://www.sandbox.paypal.com",
  "frame-ancestors 'none'",
  'upgrade-insecure-requests',
].join('; ');

function harden(response, isApi) {
  const out = new Response(response.body, response);
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) out.headers.set(k, v);
  out.headers.set('Content-Security-Policy', CSP);
  out.headers.delete('X-Powered-By');
  out.headers.delete('Server');
  // Never let a wildcard CORS header escape.
  const acao = out.headers.get('Access-Control-Allow-Origin');
  if (acao === '*') out.headers.delete('Access-Control-Allow-Origin');
  if (isApi) {
    out.headers.set('Cache-Control', 'no-store, no-cache, must-revalidate, private');
    out.headers.set('Pragma', 'no-cache');
    out.headers.set('Expires', '0');
  }
  return out;
}

export async function onRequest(context) {
  const { request, next, env } = context;
  const url = new URL(request.url);
  const isApi = url.pathname.startsWith('/api/');
  const allowOrigin = allowedOrigins(url);
  const origin = request.headers.get('Origin') || '';

  if (!isApi) return harden(await next(), false);

  if (origin && !allowOrigin(origin)) {
    return harden(errorResponse('origin_not_allowed', 403), true);
  }

  if (request.method === 'OPTIONS') {
    const headers = corsHeaders(origin, allowOrigin);
    for (const [k, v] of Object.entries(SECURITY_HEADERS)) headers.set(k, v);
    headers.set('Cache-Control', 'no-store, no-cache, must-revalidate, private');
    return new Response(null, { status: 204, headers });
  }

  const route = url.pathname.replace(/\/$/, '');
  const allowed = ALLOWED_METHODS[route];
  if (allowed && !allowed.includes(request.method)) {
    const res = errorResponse('method_not_allowed', 405, { allowed });
    res.headers.set('Allow', [...allowed, 'OPTIONS'].join(', '));
    return harden(res, true);
  }

  if (request.method === 'POST') {
    const declared = Number(request.headers.get('content-length') || 0);
    if (declared > BODY_LIMIT_BYTES) return harden(errorResponse('payload_too_large', 413), true);

    const contentType = (request.headers.get('content-type') || '').toLowerCase();
    if (!contentType.includes('application/json')) {
      return harden(errorResponse('unsupported_media_type', 415), true);
    }

    const raw = await request.text().catch(() => '');
    if (raw.length > BODY_LIMIT_BYTES) return harden(errorResponse('payload_too_large', 413), true);
    let parsed;
    try {
      parsed = JSON.parse(raw || '{}');
    } catch {
      return harden(errorResponse('invalid_json', 400), true);
    }
    if (parsed && typeof parsed === 'object' && hasProtoPollution(parsed)) {
      return harden(errorResponse('prototype_pollution_blocked', 400), true);
    }

    const ip = request.headers.get('CF-Connecting-IP') || '';
    const rl = await checkRateLimit(env, route, ip);
    if (!rl.allowed) {
      const res = errorResponse('rate_limited', 429, { retry_after: rl.retryAfter });
      res.headers.set('Retry-After', String(rl.retryAfter));
      return harden(res, true);
    }

    const rebuilt = new Request(request.url, {
      method: request.method,
      headers: request.headers,
      body: raw,
    });
    return harden(await next(rebuilt), true);
  }

  const ip = request.headers.get('CF-Connecting-IP') || '';
  const rl = await checkRateLimit(env, route, ip);
  if (!rl.allowed) {
    const res = errorResponse('rate_limited', 429, { retry_after: rl.retryAfter });
    res.headers.set('Retry-After', String(rl.retryAfter));
    return harden(res, true);
  }

  return harden(await next(), true);
}
