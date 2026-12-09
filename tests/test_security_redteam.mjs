/**
 * Automated red-team / attack simulation suite for datto-warehouse.
 *
 *   node tests/test_security_redteam.mjs                 # offline (mocked KV + fetch)
 *   node tests/test_security_redteam.mjs --live https://datto-warehouse.pages.dev
 *
 * Every simulation asserts that the attack is BLOCKED. Nothing here prints a secret.
 */
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');

const CATALOG = await import(join(root, 'functions/_lib/catalog.js'));
const MIDDLEWARE = await import(join(root, 'functions/_middleware.js'));
const paypalCreate = await import(join(root, 'functions/api/paypal/create-order.js'));
const paypalCapture = await import(join(root, 'functions/api/paypal/capture-order.js'));
const stripeCreate = await import(join(root, 'functions/api/stripe/create-session.js'));
const solanaVerify = await import(join(root, 'functions/api/solana/verify-payment.js'));
const checkRef = await import(join(root, 'functions/api/check-solana-ref.js'));
const download = await import(join(root, 'functions/api/download.js'));
const security = await import(join(root, 'functions/_lib/security.js'));

const CHEAP = 'web-ui-grounding-core';
const BUNDLE = 'all-access-pass';
const PRICE = CATALOG.getProduct(CHEAP).priceUsd;
const BUNDLE_PRICE = CATALOG.getProduct(BUNDLE).priceUsd;
const USDC = CATALOG.SOLANA_MINTS.USDC;
const MERCHANT = 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNsB';
const SIG = '5'.repeat(64);

/* ---------------- harness ---------------- */
const results = [];
async function sim(name, fn) {
  try {
    await fn();
    results.push({ name, ok: true });
    console.log(`  ✓ ${name}`);
  } catch (err) {
    results.push({ name, ok: false, err });
    console.log(`  ✗ ${name}\n      ${err.message}`);
  }
}

function makeKV() {
  const store = new Map();
  return {
    store,
    async get(k) {
      return store.has(k) ? store.get(k) : null;
    },
    async put(k, v) {
      store.set(k, v);
    },
    async delete(k) {
      store.delete(k);
    },
  };
}

function makeEnv(overrides = {}) {
  return {
    USED_TX_KV: makeKV(),
    DATASET_BUCKET: { async get(key) { return { body: new Blob([`PARQUET:${key}`]), size: 32 }; } },
    SOLANA_MERCHANT_WALLET: MERCHANT,
    SOLANA_RPC_URL: 'https://solana-rpc.publicnode.com',
    PAYPAL_CLIENT_ID: 'test-client',
    PAYPAL_SECRET: 'test-secret',
    PAYPAL_MODE: 'sandbox',
    ...overrides,
  };
}

const json = async (res) => JSON.parse(await res.text());

function post(body, url = 'https://datto-warehouse.pages.dev/api/x', headers = {}) {
  return new Request(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });
}

function get(url) {
  return new Request(url, { method: 'GET' });
}

async function withFetch(routes, fn) {
  const original = globalThis.fetch;
  globalThis.fetch = async (url, init = {}) => {
    const u = String(url);
    const bodyText = typeof init?.body === 'string' ? init.body : '';
    for (const [match, handler] of routes) {
      if (u.includes(match) || bodyText.includes(match)) {
        const out = await handler(u, init, bodyText);
        const status = typeof out?.__status === 'number' ? out.__status : 200;
        return new Response(JSON.stringify(out), { status });
      }
    }
    throw new Error(`unmocked fetch ${u}`);
  };
  try {
    return await fn();
  } finally {
    globalThis.fetch = original;
  }
}

const tokenRoute = ['/v1/oauth2/token', () => ({ access_token: 'A21AA-test' })];
const captureRoute = ({ value, customId = CHEAP, currency = 'USD', captureStatus = 'COMPLETED' }) => [
  '/capture',
  (u, init) => {
    const requestedId = u.split('/orders/')[1].split('/')[0];
    return {
      status: 'COMPLETED',
      purchase_units: [
        {
          custom_id: customId,
          reference_id: customId,
          amount: { currency_code: currency, value: String(value) },
          payments: { captures: [{ status: captureStatus, amount: { currency_code: currency, value: String(value) } }] },
        },
      ],
      id: requestedId,
    };
  },
];

function txRoute({ delta = PRICE, mint = USDC, owner = MERCHANT, err = null } = {}) {
  return [
    'getTransaction',
    () => ({
      result: {
        slot: 1,
        meta: {
          err,
          preTokenBalances: [{ accountIndex: 1, mint, owner, uiTokenAmount: { uiAmount: 500 } }],
          postTokenBalances: [{ accountIndex: 1, mint, owner, uiTokenAmount: { uiAmount: 500 + delta } }],
        },
      },
    }),
  ];
}

console.log('\nDatto red-team suite\n');

/* ============ SIM 1: price & currency tampering ============ */
await sim('SIM 1 — client-supplied price/currency/all_access are ignored', async () => {
  await withFetch(
    [
      tokenRoute,
      [
        '/v2/checkout/orders',
        (u, init) => {
          const sent = JSON.parse(init.body);
          assert.equal(sent.purchase_units[0].amount.value, BUNDLE_PRICE.toFixed(2), 'server must charge list price');
          assert.equal(sent.purchase_units[0].amount.currency_code, 'USD', 'server must charge USD');
          assert.equal(sent.purchase_units[0].custom_id, BUNDLE, 'custom_id must be the requested slug');
          return { id: 'ORDER-TAMPER', links: [{ rel: 'approve', href: 'https://paypal.test/a' }] };
        },
      ],
    ],
    async () => {
      const res = await paypalCreate.onRequestPost({
        request: post({ slug: BUNDLE, amount: 0.01, price: 0, currency: 'IDR', all_access: true }),
        env: makeEnv(),
      });
      const body = await json(res);
      assert.equal(res.status, 200);
      assert.equal(body.amount_usd, BUNDLE_PRICE, 'response must report the catalog price');
    }
  );

  // Same tampering against the Solana rail: only the on-chain amount counts.
  await withFetch([txRoute({ delta: 0.01 })], async () => {
    const res = await solanaVerify.onRequestPost({
      request: post({ slug: BUNDLE, signature: SIG, amount: BUNDLE_PRICE, all_access: true, currency: 'IDR' }),
      env: makeEnv(),
    });
    assert.equal(res.status, 403, 'underpaid transfer must be rejected');
  });
});

/* ============ SIM 2: PayPal replay & cross-slug escalation ============ */
await sim('SIM 2 — PayPal order replay / $79 order cannot unlock the $199 bundle', async () => {
  const env = makeEnv();
  let cheapGrant = null;

  await withFetch([tokenRoute, captureRoute({ value: PRICE })], async () => {
    const res = await paypalCapture.onRequestPost({ request: post({ order_id: 'ORDER-CHEAP-1', slug: CHEAP }), env });
    const body = await json(res);
    assert.equal(res.status, 200);
    cheapGrant = body.grant_id;
    assert.equal(body.all_access, false);
  });

  // Replay the same order against the bundle.
  await withFetch([tokenRoute, captureRoute({ value: BUNDLE_PRICE, customId: BUNDLE })], async () => {
    const res = await paypalCapture.onRequestPost({ request: post({ order_id: 'ORDER-CHEAP-1', slug: BUNDLE }), env });
    assert.equal(res.status, 409, 'reused order id must conflict');
  });

  // Escalation attempt: a $199 capture whose order was created for the cheap slug.
  await withFetch([tokenRoute, captureRoute({ value: BUNDLE_PRICE, customId: CHEAP })], async () => {
    const res = await paypalCapture.onRequestPost({ request: post({ order_id: 'ORDER-NEW-2', slug: BUNDLE }), env });
    assert.equal(res.status, 409, 'custom_id mismatch must conflict');
  });

  // And the cheap grant still cannot download the bundle.
  const res = await download.onRequestPost({
    request: post({ dataset_slug: BUNDLE, grant_id: cheapGrant }),
    env,
  });
  assert.equal(res.status, 403);
});

/* ============ SIM 3: Solana attack vectors ============ */
await sim('SIM 3 — Solana underpay / fake mint / wrong recipient / failed tx / replay', async () => {
  const cases = [
    ['underpay', txRoute({ delta: PRICE - 0.01 }), 403],
    ['fake mint', txRoute({ mint: 'FakeMint111111111111111111111111111111111111' }), 403],
    ['wrong recipient', txRoute({ owner: 'Attacker1111111111111111111111111111111111111' }), 403],
    ['failed tx', txRoute({ err: { InstructionError: [0, 'Custom'] } }), 403],
  ];
  for (const [label, route, status] of cases) {
    await withFetch([route], async () => {
      const res = await solanaVerify.onRequestPost({
        request: post({ signature: SIG, slug: CHEAP }),
        env: makeEnv(),
      });
      assert.equal(res.status, status, `${label} must be blocked`);
    });
  }

  const env = makeEnv();
  await withFetch([txRoute({ delta: PRICE })], async () => {
    const ok = await solanaVerify.onRequestPost({ request: post({ signature: SIG, slug: CHEAP }), env });
    assert.equal(ok.status, 200);
  });
  await withFetch([txRoute({ delta: PRICE })], async () => {
    const replay = await solanaVerify.onRequestPost({
      request: post({ signature: SIG, slug: 'cookie-consent-modal-traps' }),
      env,
    });
    assert.equal(replay.status, 409, 'same signature for another slug must conflict');
  });
});

/* ============ SIM 4: path traversal ============ */
await sim('SIM 4 — path traversal / arbitrary file read are rejected', async () => {
  const payloads = [
    '../../etc/passwd',
    '../wrangler.toml',
    `${CHEAP}/../../secret`,
    '%2e%2e%2f%2e%2e%2fetc%2fpasswd',
    `${CHEAP}\u0000.parquet`,
    '..\\..\\windows\\system32',
    '/etc/passwd',
    'web-ui-grounding-core.parquet',
  ];
  for (const dataset_slug of payloads) {
    const res = await download.onRequestPost({
      request: post({ dataset_slug, grant_id: 'a'.repeat(64) }),
      env: makeEnv(),
    });
    assert.ok([400, 403, 404].includes(res.status), `${JSON.stringify(dataset_slug)} -> ${res.status}`);
    assert.notEqual(res.status, 200);
    const body = await json(res);
    assert.ok(!JSON.stringify(body).includes('etc/passwd'), 'no filesystem echo');
  }
});

/* ============ SIM 5: grant abuse ============ */
await sim('SIM 5 — forged / cross-slug / expired / exhausted grants are refused', async () => {
  const env = makeEnv();
  let grantId;
  await withFetch([tokenRoute, captureRoute({ value: PRICE })], async () => {
    grantId = (await json(await paypalCapture.onRequestPost({ request: post({ order_id: 'ORDER-G1', slug: CHEAP }), env }))).grant_id;
  });

  for (const bad of ['', 'deadbeef', 'f'.repeat(64), null, 123, { $ne: null }]) {
    const res = await download.onRequestPost({ request: post({ dataset_slug: CHEAP, grant_id: bad }), env });
    assert.ok([400, 403].includes(res.status), `grant ${JSON.stringify(bad)} -> ${res.status}`);
  }

  const cross = await download.onRequestPost({
    request: post({ dataset_slug: 'cookie-consent-modal-traps', grant_id: grantId }),
    env,
  });
  assert.equal(cross.status, 403, 'single-dataset grant must not read another slug');

  // Expired grant
  const raw = JSON.parse(await env.USED_TX_KV.get(`grant:${grantId}`));
  await env.USED_TX_KV.put(
    `grant:${grantId}`,
    JSON.stringify({ ...raw, expires_at: new Date(Date.now() - 1000).toISOString() })
  );
  const expired = await download.onRequestPost({ request: post({ dataset_slug: CHEAP, grant_id: grantId }), env });
  assert.equal(expired.status, 403);

  // Exhausted grant
  await env.USED_TX_KV.put(
    `grant:${grantId}`,
    JSON.stringify({ ...raw, downloads: raw.max_downloads })
  );
  const exhausted = await download.onRequestPost({ request: post({ dataset_slug: CHEAP, grant_id: grantId }), env });
  assert.equal(exhausted.status, 403);
});

/* ============ SIM 6: concurrency / race ============ */
await sim('SIM 6 — 10 parallel verifications of one signature yield at most one grant', async () => {
  const env = makeEnv();
  await withFetch([txRoute({ delta: PRICE })], async () => {
    const attempts = await Promise.all(
      Array.from({ length: 10 }, () =>
        solanaVerify.onRequestPost({ request: post({ signature: SIG, slug: CHEAP }), env }).then(async (r) => ({
          status: r.status,
          body: await json(r),
        }))
      )
    );
    const granted = attempts.filter((a) => a.body?.grant_id);
    const uniqueGrants = new Set(granted.map((a) => a.body.grant_id));
    assert.ok(uniqueGrants.size <= 1, `expected <=1 grant, got ${uniqueGrants.size}`);
    const created = attempts.filter((a) => a.status === 200 && !a.body.replay);
    assert.ok(created.length <= 1, `expected <=1 first-time grant, got ${created.length}`);
    const rejected = attempts.filter((a) => a.status === 409);
    assert.ok(rejected.length >= 1, 'concurrent losers must be rejected with 409');
  });
});

/* ============ SIM 7: XSS / injection / prototype pollution ============ */
await sim('SIM 7 — XSS, SQLi/NoSQLi and prototype pollution are rejected without 500', async () => {
  const xss = '<script>alert(1)</script>';
  const proto = '{"__proto__":{"admin":true},"slug":"web-ui-grounding-core"}';
  const protoNested = '{"slug":"web-ui-grounding-core","meta":{"constructor":{"prototype":{"admin":true}}}}';
  const sqli = "' OR 1=1--";
  const nosql = { $ne: null };

  const cases = [
    ['create-order xss slug', () => paypalCreate.onRequestPost({ request: post({ slug: xss }), env: makeEnv() })],
    ['create-order proto', () => paypalCreate.onRequestPost({ request: post(proto), env: makeEnv() })],
    ['create-order proto nested', () => paypalCreate.onRequestPost({ request: post(protoNested), env: makeEnv() })],
    ['capture sqli order id', () => paypalCapture.onRequestPost({ request: post({ order_id: sqli, slug: CHEAP }), env: makeEnv() })],
    ['solana nosql signature', () => solanaVerify.onRequestPost({ request: post({ signature: nosql, slug: CHEAP }), env: makeEnv() })],
    ['download xss slug', () => download.onRequestPost({ request: post({ dataset_slug: xss, grant_id: 'a'.repeat(64) }), env: makeEnv() })],
    ['stripe xss slug', () => stripeCreate.onRequestPost({ request: post({ slug: xss }), env: makeEnv({ STRIPE_SECRET_KEY: 'sk_test' }) })],
  ];

  for (const [label, run] of cases) {
    const res = await run();
    assert.ok(res.status >= 400 && res.status < 500, `${label}: ${res.status}`);
    const text = await res.text();
    assert.ok(!text.includes('<script>'), `${label}: reflected payload`);
    assert.ok(!/stack|at \w+ \(/.test(text), `${label}: stack leak`);
  }

  // Prototype pollution must not pollute Object.prototype.
  await paypalCreate.onRequestPost({ request: post(proto), env: makeEnv() }).catch(() => {});
  assert.equal({}.admin, undefined, 'Object.prototype was polluted');
});

/* ============ SIM 8: CORS, method tampering, payload DoS ============ */
await sim('SIM 8 — evil origin, wrong methods and oversized payloads are blocked', async () => {
  const env = makeEnv();
  const next = async () => new Response(JSON.stringify({ ok: true }), { status: 200 });

  const evil = await MIDDLEWARE.onRequest({
    request: new Request(`https://datto-warehouse.pages.dev/api/download`, {
      method: 'POST',
      headers: { Origin: 'https://evil-attacker.com', 'Content-Type': 'application/json' },
      body: '{}',
    }),
    next,
    env,
  });
  assert.equal(evil.status, 403);
  assert.equal(evil.headers.get('Access-Control-Allow-Origin'), null, 'no ACAO for evil origin');

  for (const method of ['DELETE', 'PUT', 'PATCH']) {
    const res = await MIDDLEWARE.onRequest({
      request: new Request(`https://datto-warehouse.pages.dev/api/download`, { method, headers: { 'Content-Type': 'application/json' } }),
      next,
      env,
    });
    assert.equal(res.status, 405, `${method} must be 405`);
    assert.ok(res.headers.get('Allow')?.includes('POST'));
  }

  const big = 'x'.repeat(120 * 1024);
  const huge = await MIDDLEWARE.onRequest({
    request: new Request(`https://datto-warehouse.pages.dev/api/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_slug: CHEAP, pad: big }),
    }),
    next,
    env,
  });
  assert.equal(huge.status, 413, 'oversized body must be 413');

  const wrongType = await MIDDLEWARE.onRequest({
    request: new Request(`https://datto-warehouse.pages.dev/api/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'text/plain' },
      body: 'slug=x',
    }),
    next,
    env,
  });
  assert.equal(wrongType.status, 415);

  // Security headers must be present on API responses.
  const ok = await MIDDLEWARE.onRequest({
    request: new Request(`https://datto-warehouse.pages.dev/api/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_slug: CHEAP }),
    }),
    next,
    env,
  });
  assert.match(ok.headers.get('Cache-Control') || '', /no-store/);
  assert.equal(ok.headers.get('X-Frame-Options'), 'DENY');
  assert.equal(ok.headers.get('X-Content-Type-Options'), 'nosniff');
  assert.match(ok.headers.get('Content-Security-Policy') || '', /frame-ancestors 'none'/);
  assert.match(ok.headers.get('Strict-Transport-Security') || '', /max-age=31536000/);
  assert.ok(!/unsafe-eval/.test(ok.headers.get('Content-Security-Policy') || ''), 'CSP must not allow unsafe-eval');
});

/* ============ SIM 9: rate limit ============ */
await sim('SIM 9 — rate limiter returns 429 with Retry-After past the threshold', async () => {
  const env = makeEnv();
  const next = async () => new Response('{}', { status: 200 });
  const ip = '203.0.113.9';
  let firstBlock = null;
  for (let i = 0; i < 40; i += 1) {
    const res = await MIDDLEWARE.onRequest({
      request: new Request(`https://datto-warehouse.pages.dev/api/download`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': ip },
        body: JSON.stringify({ dataset_slug: CHEAP, n: i }),
      }),
      next,
      env,
    });
    if (res.status === 429) {
      firstBlock = { at: i + 1, retryAfter: res.headers.get('Retry-After') };
      break;
    }
  }
  assert.ok(firstBlock, 'limiter never triggered');
  assert.ok(firstBlock.at <= security.RATE_LIMITS['/api/download'].limit + 1, `allowed ${firstBlock.at} requests`);
  assert.ok(Number(firstBlock.retryAfter) > 0, 'missing Retry-After');
});

/* ============ SIM 10: live production probe ============ */
const liveBase = process.argv.includes('--live') ? process.argv[process.argv.indexOf('--live') + 1] : null;

if (liveBase) {
  await sim('SIM 10 — live headers, CORS, method and traversal hardening', async () => {
    const base = liveBase.replace(/\/$/, '');
    const page = await fetch(`${base}/`, { headers: { 'User-Agent': 'datto-redteam' } });
    assert.equal(page.status, 200);
    const h = page.headers;
    assert.match(h.get('content-security-policy') || '', /default-src 'self'/, 'CSP missing');
    assert.match(h.get('strict-transport-security') || '', /max-age=31536000/, 'HSTS missing');
    assert.equal(h.get('x-frame-options'), 'DENY');
    assert.equal(h.get('x-content-type-options'), 'nosniff');
    assert.match(h.get('referrer-policy') || '', /strict-origin/);

    const api = await fetch(`${base}/api/payment-config`);
    assert.match(api.headers.get('cache-control') || '', /no-store/, 'API must not be cacheable');
    assert.equal(api.headers.get('pragma'), 'no-cache');

    const evil = await fetch(`${base}/api/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Origin: 'https://evil-attacker.com' },
      body: JSON.stringify({ dataset_slug: CHEAP }),
    });
    assert.equal(evil.status, 403, 'evil origin not rejected');
    assert.equal(evil.headers.get('access-control-allow-origin'), null);

    const del = await fetch(`${base}/api/download`, { method: 'DELETE' });
    assert.equal(del.status, 405);

    const traversal = await fetch(`${base}/api/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_slug: '../../etc/passwd', grant_id: 'a'.repeat(64) }),
    });
    assert.ok([400, 403, 404].includes(traversal.status), `traversal -> ${traversal.status}`);

    const big = await fetch(`${base}/api/download`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_slug: CHEAP, pad: 'x'.repeat(120 * 1024) }),
    });
    assert.equal(big.status, 413, 'oversized body not rejected live');
  });

  await sim('SIM 10b — live rate limiting returns 429', async () => {
    const base = liveBase.replace(/\/$/, '');
    let blocked = null;
    for (let i = 0; i < 45; i += 1) {
      const res = await fetch(`${base}/api/download`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ dataset_slug: CHEAP, n: i }),
      });
      if (res.status === 429) {
        blocked = res.headers.get('retry-after');
        break;
      }
    }
    assert.ok(blocked, 'live rate limiter never triggered');
  });
}

/* ---------------- summary ---------------- */
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length} passed, ${failed.length} failed`);
if (failed.length) {
  for (const f of failed) console.error(`\nFAIL: ${f.name}\n${f.err.stack}`);
  process.exit(1);
}
