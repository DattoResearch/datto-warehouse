/**
 * V5 payment suite — runs the real Cloudflare Pages Functions in Node with a mocked
 * env + fetch, so every price/verification rule is exercised without network access.
 *
 *   node tests/test_v5_payments.mjs
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');

const CATALOG = await import(join(root, 'functions/_lib/catalog.js'));
const paymentConfig = await import(join(root, 'functions/api/payment-config.js'));
const paypalCreate = await import(join(root, 'functions/api/paypal/create-order.js'));
const paypalCapture = await import(join(root, 'functions/api/paypal/capture-order.js'));
const stripeCreate = await import(join(root, 'functions/api/stripe/create-session.js'));
const stripeVerify = await import(join(root, 'functions/api/stripe/verify-session.js'));
const solanaVerify = await import(join(root, 'functions/api/solana/verify-payment.js'));
const solanaRef = await import(join(root, 'functions/api/check-solana-ref.js'));
const download = await import(join(root, 'functions/api/download.js'));

const datasetsJson = JSON.parse(readFileSync(join(root, 'data/datasets.json'), 'utf8'));
const PRICE = Object.fromEntries(datasetsJson.datasets.map((d) => [d.slug, d.price_usd]));
const BUNDLE_PRICE = datasetsJson.all_access_pass?.price_usd ?? 199;
const BUNDLES = Object.fromEntries((datasetsJson.bundles || []).map((b) => [b.slug, b]));
const BUNDLE_SLUG = 'bundle-digital-agents';
const BUNDLE_DEF = BUNDLES[BUNDLE_SLUG];
const SLUG = 'web-ui-grounding-core';
const OTHER = 'cookie-consent-modal-traps';

/* ---------------- harness ---------------- */
const results = [];
async function test(name, fn) {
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
    DATASET_BUCKET: {
      async get(key) {
        return { body: new Blob([`PARQUET:${key}`]), size: 32 };
      },
    },
    SOLANA_MERCHANT_WALLET: 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs',
    SOLANA_RPC_URL: 'https://solana-rpc.publicnode.com',
    PAYPAL_CLIENT_ID: 'client-123',
    PAYPAL_SECRET: 'secret-456',
    PAYPAL_MODE: 'sandbox',
    ...overrides,
  };
}

function req(body, url = 'https://datto-warehouse.pages.dev/api/x') {
  return new Request(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

function get(url) {
  return new Request(url, { method: 'GET' });
}

async function json(res) {
  return JSON.parse(await res.text());
}

/** Install a fetch stub for the duration of a callback. */
async function withFetch(routes, fn) {
  const original = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    const u = String(url);
    const bodyText = typeof init?.body === 'string' ? init.body : '';
    calls.push({ url: u, init });
    for (const [match, handler] of routes) {
      if (u.includes(match) || bodyText.includes(match)) {
        const out = await handler(u, init, bodyText);
        // handlers return a plain JSON body; use { __status } only to force an HTTP error code
        const status = typeof out?.__status === 'number' ? out.__status : 200;
        return new Response(JSON.stringify(out), { status });
      }
    }
    throw new Error(`unmocked fetch: ${u} ${bodyText.slice(0, 80)}`);
  };
  try {
    return await fn(calls);
  } finally {
    globalThis.fetch = original;
  }
}

const paypalTokenRoute = ['/v1/oauth2/token', () => ({ access_token: 'A21AA-test' })];

function captureRoute({ status = 'COMPLETED', value, currency = 'USD', customId = SLUG, captureStatus = 'COMPLETED' }) {
  return [
    '/capture',
    () => ({
      status,
      purchase_units: [
        {
          custom_id: customId,
          amount: { currency_code: currency, value: String(value) },
          payments: { captures: [{ status: captureStatus, amount: { currency_code: currency, value: String(value) } }] },
        },
      ],
    }),
  ];
}

console.log('\nDatto V5 payment suite\n');

/* ---------------- catalog ---------------- */
await test('catalog prices match data/datasets.json exactly', () => {
  for (const [slug, price] of Object.entries(PRICE)) {
    assert.equal(CATALOG.getProduct(slug).priceUsd, price, `price drift for ${slug}`);
  }
  assert.equal(CATALOG.getProduct('all-access-pass').priceUsd, BUNDLE_PRICE);
  assert.equal(CATALOG.allDatasetSlugs().length, datasetsJson.datasets.length);
});

await test('catalog bundle prices match data/datasets.json exactly', () => {
  for (const bundle of datasetsJson.bundles || []) {
    assert.equal(CATALOG.getProduct(bundle.slug).priceUsd, bundle.price_usd, `bundle price drift for ${bundle.slug}`);
    assert.deepEqual(CATALOG.includedSlugs(bundle.slug), bundle.included_slugs);
  }
  assert.equal(CATALOG.getProduct('all-access-vault').slug, 'all-access-pass');
  assert.equal(CATALOG.isPurchasable({ status: 'coming_soon' }), false);
});

await test('catalog rejects unknown / sanitized slugs', () => {
  assert.equal(CATALOG.getProduct('../../etc/passwd'), null);
  assert.equal(CATALOG.getProduct(''), null);
  assert.equal(CATALOG.getProduct(null), null);
  assert.equal(CATALOG.getProduct('<script>'), null);
});

/* ---------------- payment-config ---------------- */
await test('GET /api/payment-config returns public config (paypal enabled)', async () => {
  const res = await paymentConfig.onRequestGet({ env: makeEnv() });
  const body = await json(res);
  assert.equal(res.status, 200);
  assert.equal(body.paypal_enabled, true);
  assert.equal(body.paypal_mode, 'sandbox');
  assert.equal(body.stripe_enabled, false);
  assert.equal(body.solana.recipient, 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs');
  assert.equal(body.solana.usdc_mint, CATALOG.SOLANA_MINTS.USDC);
  assert.equal(body.solana.usdt_mint, CATALOG.SOLANA_MINTS.USDT);
  assert.ok(!('PAYPAL_SECRET' in body) && !('STRIPE_SECRET_KEY' in body), 'secrets must never leak');
});

await test('GET /api/payment-config reports disabled rails when unset', async () => {
  const res = await paymentConfig.onRequestGet({ env: { SOLANA_MERCHANT_WALLET: 'x' } });
  const body = await json(res);
  assert.equal(body.paypal_enabled, false);
  assert.equal(body.stripe_enabled, false);
  assert.equal(body.paypal_client_id, '');
});

/* ---------------- PayPal ---------------- */
await test('POST /api/paypal/create-order 503 when unconfigured', async () => {
  const res = await paypalCreate.onRequestPost({
    request: req({ slug: SLUG }),
    env: makeEnv({ PAYPAL_CLIENT_ID: '', PAYPAL_SECRET: '' }),
  });
  assert.equal(res.status, 503);
  assert.equal((await json(res)).error, 'paypal_not_configured');
});

await test('POST /api/paypal/create-order 404 for unknown slug', async () => {
  const res = await paypalCreate.onRequestPost({ request: req({ slug: 'nope' }), env: makeEnv() });
  assert.equal(res.status, 404);
});

await test('POST /api/paypal/create-order uses server price and custom_id', async () => {
  await withFetch(
    [
      paypalTokenRoute,
      [
        '/v2/checkout/orders',
        (u, init) => {
          const sent = JSON.parse(init.body);
          assert.equal(sent.purchase_units[0].amount.value, PRICE[SLUG].toFixed(2));
          assert.equal(sent.purchase_units[0].custom_id, SLUG);
          return { id: 'ORDER-777', status: 'CREATED', links: [{ rel: 'approve', href: 'https://paypal.test/approve' }] };
        },
      ],
    ],
    async () => {
      const res = await paypalCreate.onRequestPost({ request: req({ slug: SLUG }), env: makeEnv() });
      const body = await json(res);
      assert.equal(res.status, 200);
      assert.equal(body.order_id, 'ORDER-777');
      assert.equal(body.amount_usd, PRICE[SLUG]);
      assert.equal(body.approve_url, 'https://paypal.test/approve');
    }
  );
});

await test('POST /api/paypal/create-order ignores a client-supplied price', async () => {
  await withFetch([paypalTokenRoute, ['/v2/checkout/orders', () => ({ id: 'ORDER-778', links: [] })]], async () => {
    const res = await paypalCreate.onRequestPost({
      request: req({ slug: SLUG, price_usd: 0.01, amount: 1 }),
      env: makeEnv(),
    });
    assert.equal((await json(res)).amount_usd, PRICE[SLUG]);
  });
});

await test('POST /api/paypal/create-order uses the server bundle price', async () => {
  await withFetch(
    [
      paypalTokenRoute,
      [
        '/v2/checkout/orders',
        (u, init) => {
          const sent = JSON.parse(init.body);
          assert.equal(sent.purchase_units[0].amount.value, Number(BUNDLE_DEF.price_usd).toFixed(2));
          assert.equal(sent.purchase_units[0].custom_id, BUNDLE_SLUG);
          return { id: 'ORDER-BUNDLE-CREATE', links: [{ rel: 'approve', href: 'https://paypal.test/bundle' }] };
        },
      ],
    ],
    async () => {
      const res = await paypalCreate.onRequestPost({ request: req({ slug: BUNDLE_SLUG }), env: makeEnv() });
      const body = await json(res);
      assert.equal(res.status, 200);
      assert.equal(body.bundle, true);
      assert.equal(body.bundle_slug_count, BUNDLE_DEF.included_slugs.length);
    }
  );
});

await test('POST /api/paypal/capture-order rejects amount mismatch', async () => {
  await withFetch([paypalTokenRoute, captureRoute({ value: '1.00' })], async () => {
    const res = await paypalCapture.onRequestPost({
      request: req({ order_id: 'ORDER-1', slug: SLUG }),
      env: makeEnv(),
    });
    assert.equal(res.status, 409);
    assert.equal((await json(res)).error, 'amount_mismatch');
  });
});

await test('POST /api/paypal/capture-order rejects slug mismatch', async () => {
  await withFetch([paypalTokenRoute, captureRoute({ value: PRICE[SLUG], customId: OTHER })], async () => {
    const res = await paypalCapture.onRequestPost({
      request: req({ order_id: 'ORDER-2', slug: SLUG }),
      env: makeEnv(),
    });
    assert.equal(res.status, 409);
    assert.equal((await json(res)).error, 'slug_mismatch');
  });
});

await test('POST /api/paypal/capture-order rejects non-USD and refunded captures', async () => {
  await withFetch([paypalTokenRoute, captureRoute({ value: PRICE[SLUG], currency: 'EUR' })], async () => {
    const res = await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-3', slug: SLUG }), env: makeEnv() });
    assert.equal(res.status, 409);
  });
  await withFetch([paypalTokenRoute, captureRoute({ value: PRICE[SLUG], captureStatus: 'PENDING' })], async () => {
    const res = await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-4', slug: SLUG }), env: makeEnv() });
    assert.equal(res.status, 402);
  });
});

await test('POST /api/paypal/capture-order issues a grant and replays idempotently', async () => {
  const env = makeEnv();
  await withFetch([paypalTokenRoute, captureRoute({ value: PRICE[SLUG] })], async () => {
    const first = await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-9', slug: SLUG }), env });
    const body = await json(first);
    assert.equal(first.status, 200);
    assert.match(body.grant_id, /^[a-f0-9]{64}$/i, 'grant id must be 256-bit hex');
    assert.equal(body.all_access, false);

    const stored = JSON.parse(await env.USED_TX_KV.get(`grant:${body.grant_id}`));
    assert.deepEqual(stored.slugs, [SLUG]);
    assert.equal(stored.method, 'paypal');

    const second = await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-9', slug: SLUG }), env });
    const replay = await json(second);
    assert.equal(replay.grant_id, body.grant_id);
    assert.equal(replay.replay, true);
  });
});

await test('PayPal All-Access capture unlocks every dataset slug', async () => {
  const env = makeEnv();
  await withFetch(
    [paypalTokenRoute, captureRoute({ value: BUNDLE_PRICE, customId: 'all-access-pass' })],
    async () => {
      const res = await paypalCapture.onRequestPost({
        request: req({ order_id: 'ORDER-BUNDLE', slug: 'all-access-pass' }),
        env,
      });
      const body = await json(res);
      assert.equal(body.all_access, true);
      assert.equal(body.download_count, datasetsJson.datasets.length);
      const stored = JSON.parse(await env.USED_TX_KV.get(`grant:${body.grant_id}`));
      assert.equal(stored.slugs.length, datasetsJson.datasets.length);
      assert.ok(stored.max_downloads >= datasetsJson.datasets.length);
    }
  );
});

await test('PayPal bundle capture grants only the bundle slugs', async () => {
  const env = makeEnv();
  await withFetch(
    [paypalTokenRoute, captureRoute({ value: BUNDLE_DEF.price_usd, customId: BUNDLE_SLUG })],
    async () => {
      const res = await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-BUNDLE-2', slug: BUNDLE_SLUG }), env });
      const body = await json(res);
      assert.equal(res.status, 200);
      assert.equal(body.all_access, false);
      assert.equal(body.bundle, true);
      assert.equal(body.download_count, BUNDLE_DEF.included_slugs.length);
      const stored = JSON.parse(await env.USED_TX_KV.get(`grant:${body.grant_id}`));
      assert.deepEqual(stored.slugs, BUNDLE_DEF.included_slugs);
      assert.ok(stored.max_downloads >= BUNDLE_DEF.included_slugs.length);

      const inside = await download.onRequestPost({ request: req({ dataset_slug: BUNDLE_DEF.included_slugs[0], grant_id: body.grant_id }), env });
      assert.equal(inside.status, 200);
      const outside = await download.onRequestPost({ request: req({ dataset_slug: '025-industrial-panel-gauge-reading', grant_id: body.grant_id }), env });
      assert.equal(outside.status, 403);
      assert.equal((await json(outside)).error, 'grant_does_not_cover_slug');
    }
  );
});

/* ---------------- Stripe ---------------- */
await test('POST /api/stripe/create-session 503 when STRIPE_SECRET_KEY missing', async () => {
  const res = await stripeCreate.onRequestPost({
    request: req({ slug: SLUG }),
    env: makeEnv({ STRIPE_SECRET_KEY: '' }),
  });
  const body = await json(res);
  assert.equal(res.status, 503);
  assert.equal(body.error, 'stripe_not_configured');
});

await test('POST /api/stripe/create-session sends price_data in cents from the catalog', async () => {
  await withFetch(
    [
      [
        'api.stripe.com/v1/checkout/sessions',
        (u, init) => {
          const form = new URLSearchParams(init.body);
          assert.equal(form.get('line_items[0][price_data][unit_amount]'), String(Math.round(PRICE[SLUG] * 100)));
          assert.equal(form.get('metadata[slug]'), SLUG);
          assert.equal(form.get('mode'), 'payment');
          assert.match(form.get('success_url'), /stripe_session_id=\{CHECKOUT_SESSION_ID\}/);
          return { id: 'cs_test_123', url: 'https://checkout.stripe.com/c/pay/cs_test_123' };
        },
      ],
    ],
    async () => {
      const res = await stripeCreate.onRequestPost({
        request: req({ slug: SLUG }),
        env: makeEnv({ STRIPE_SECRET_KEY: 'sk_test_x' }),
      });
      const body = await json(res);
      assert.equal(res.status, 200);
      assert.equal(body.session_id, 'cs_test_123');
      assert.match(body.url, /checkout\.stripe\.com/);
    }
  );
});

await test('POST /api/stripe/verify-session rejects unpaid, wrong amount, wrong slug', async () => {
  const env = makeEnv({ STRIPE_SECRET_KEY: 'sk_test_x' });
  const mk = (over) => [
    [
      'api.stripe.com/v1/checkout/sessions',
      () => ({ payment_status: 'paid', amount_total: PRICE[SLUG] * 100, metadata: { slug: SLUG }, ...over }),
    ],
  ];

  await withFetch(mk({ payment_status: 'unpaid' }), async () => {
    const res = await stripeVerify.onRequestPost({ request: req({ session_id: 'cs_test_abc123456', slug: SLUG }), env });
    assert.equal(res.status, 402);
  });
  await withFetch(mk({ amount_total: 100 }), async () => {
    const res = await stripeVerify.onRequestPost({ request: req({ session_id: 'cs_test_abc123456', slug: SLUG }), env });
    assert.equal(res.status, 409);
    assert.equal((await json(res)).error, 'amount_mismatch');
  });
  await withFetch(mk({ metadata: { slug: OTHER } }), async () => {
    const res = await stripeVerify.onRequestPost({ request: req({ session_id: 'cs_test_abc123456', slug: SLUG }), env });
    assert.equal(res.status, 409);
    assert.equal((await json(res)).error, 'slug_mismatch');
  });
});

await test('POST /api/stripe/verify-session issues a grant when paid and exact', async () => {
  const env = makeEnv({ STRIPE_SECRET_KEY: 'sk_test_x' });
  await withFetch(
    [['api.stripe.com/v1/checkout/sessions', () => ({ payment_status: 'paid', amount_total: PRICE[SLUG] * 100, metadata: { slug: SLUG } })]],
    async () => {
      const res = await stripeVerify.onRequestPost({ request: req({ session_id: 'cs_test_abc123456', slug: SLUG }), env });
      const body = await json(res);
      assert.equal(res.status, 200);
      assert.ok(body.grant_id);
      assert.equal(body.method, 'stripe');
    }
  );
});

await test('POST /api/stripe/verify-session rejects malformed session ids', async () => {
  const env = makeEnv({ STRIPE_SECRET_KEY: 'sk_test_x' });
  const res = await stripeVerify.onRequestPost({ request: req({ session_id: '../../etc', slug: SLUG }), env });
  assert.equal(res.status, 400);
});

/* ---------------- Solana ---------------- */
function txRoute({ delta = PRICE[SLUG], mint = CATALOG.SOLANA_MINTS.USDC, err = null } = {}) {
  return [
    'getTransaction',
    () => ({
      result: {
        slot: 123,
        meta: {
          err,
          preTokenBalances: [{ accountIndex: 1, mint, owner: 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs', uiTokenAmount: { uiAmount: 500 } }],
          postTokenBalances: [
            { accountIndex: 1, mint, owner: 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs', uiTokenAmount: { uiAmount: 500 + delta } },
          ],
        },
      },
    }),
  ];
}

const SIG = '5'.repeat(64);

await test('POST /api/solana/verify-payment issues a grant for a sufficient transfer', async () => {
  const env = makeEnv();
  await withFetch([txRoute({ delta: PRICE[SLUG] })], async () => {
    const res = await solanaVerify.onRequestPost({ request: req({ signature: SIG, slug: SLUG }), env });
    const body = await json(res);
    assert.equal(res.status, 200);
    assert.ok(body.grant_id);
    assert.equal(body.token, 'USDC');
    assert.equal(body.all_access, false);
  });
});

await test('POST /api/solana/verify-payment issues a bundle grant with scoped slugs', async () => {
  const env = makeEnv();
  await withFetch([txRoute({ delta: BUNDLE_DEF.price_usd })], async () => {
    const res = await solanaVerify.onRequestPost({ request: req({ signature: SIG, slug: BUNDLE_SLUG }), env });
    const body = await json(res);
    assert.equal(res.status, 200);
    assert.equal(body.bundle, true);
    assert.equal(body.download_count, BUNDLE_DEF.included_slugs.length);
    const stored = JSON.parse(await env.USED_TX_KV.get(`grant:${body.grant_id}`));
    assert.deepEqual(stored.slugs, BUNDLE_DEF.included_slugs);
  });
});

await test('POST /api/solana/verify-payment rejects an underpayment', async () => {
  await withFetch([txRoute({ delta: 1 })], async () => {
    const res = await solanaVerify.onRequestPost({ request: req({ signature: SIG, slug: SLUG }), env: makeEnv() });
    assert.equal(res.status, 403);
    assert.equal((await json(res)).error, 'insufficient_amount');
  });
});

await test('POST /api/solana/verify-payment blocks replay for a different slug', async () => {
  const env = makeEnv();
  await withFetch([txRoute({ delta: PRICE[SLUG] })], async () => {
    const first = await solanaVerify.onRequestPost({ request: req({ signature: SIG, slug: SLUG }), env });
    assert.equal(first.status, 200);
    const second = await solanaVerify.onRequestPost({ request: req({ signature: SIG, slug: OTHER }), env });
    assert.equal(second.status, 409);
    assert.equal((await json(second)).error, 'signature_already_redeemed');
  });
});

await test('GET /api/check-solana-ref validates the reference key', async () => {
  const res = await solanaRef.onRequestGet({ request: get('https://x/api/check-solana-ref?ref=bad'), env: makeEnv() });
  assert.equal(res.status, 400);
});

await test('GET /api/check-solana-ref returns found without grant when slug is omitted', async () => {
  const ref = '7'.repeat(44);
  await withFetch(
    [
      [
        'getSignaturesForAddress',
        () => ({ result: [{ signature: SIG, slot: 5, err: null }] }),
      ],
    ],
    async () => {
      const res = await solanaRef.onRequestGet({
        request: get(`https://x/api/check-solana-ref?ref=${ref}`),
        env: makeEnv(),
      });
      const body = await json(res);
      assert.equal(res.status, 200);
      assert.equal(body.found, true);
      assert.equal(body.signature, SIG);
      assert.equal(body.grant_id, undefined);
    }
  );
});

await test('GET /api/check-solana-ref verifies and grants when slug is present', async () => {
  const ref = '7'.repeat(44);
  await withFetch(
    [
      ['getSignaturesForAddress', () => ({ result: [{ signature: SIG, slot: 5, err: null }] })],
      txRoute({ delta: PRICE[SLUG] }),
    ],
    async () => {
      const env = makeEnv();
      const res = await solanaRef.onRequestGet({
        request: get(`https://x/api/check-solana-ref?ref=${ref}&slug=${SLUG}`),
        env,
      });
      const body = await json(res);
      assert.equal(body.found, true);
      assert.equal(body.verified, true);
      assert.ok(body.grant_id);
    }
  );
});

/* ---------------- download ---------------- */
await test('POST /api/download requires a grant (402) and rejects unknown slugs', async () => {
  const env = makeEnv();
  const noGrant = await download.onRequestPost({ request: req({ dataset_slug: SLUG }), env });
  assert.equal(noGrant.status, 402);
  const badSlug = await download.onRequestPost({ request: req({ dataset_slug: 'nope', grant_id: 'x' }), env });
  assert.equal(badSlug.status, 404);
});

await test('POST /api/download rejects forged and expired grants', async () => {
  const res = await download.onRequestPost({
    request: req({ dataset_slug: SLUG, grant_id: 'deadbeefdeadbeefdeadbeef' }),
    env: makeEnv(),
  });
  assert.equal(res.status, 403);
  assert.equal((await json(res)).error, 'invalid_or_expired_grant');
});

await test('POST /api/download streams R2 only for a covered slug', async () => {
  const env = makeEnv();
  await withFetch([paypalTokenRoute, captureRoute({ value: PRICE[SLUG] })], async () => {
    const grant = await json(await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-DL', slug: SLUG }), env }));

    const ok = await download.onRequestPost({
      request: req({ dataset_slug: SLUG, grant_id: grant.grant_id }),
      env,
    });
    assert.equal(ok.status, 200);
    assert.equal(ok.headers.get('Content-Type'), 'application/octet-stream');
    assert.match(ok.headers.get('Content-Disposition'), new RegExp(`${SLUG}\\.parquet`));

    const denied = await download.onRequestPost({
      request: req({ dataset_slug: OTHER, grant_id: grant.grant_id }),
      env,
    });
    assert.equal(denied.status, 403);
    assert.equal((await json(denied)).error, 'grant_does_not_cover_slug');
  });
});

await test('All-Access grant returns a 17-file manifest and unlocks any slug', async () => {
  const env = makeEnv();
  await withFetch(
    [paypalTokenRoute, captureRoute({ value: BUNDLE_PRICE, customId: 'all-access-pass' })],
    async () => {
      const grant = await json(
        await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-VAULT', slug: 'all-access-pass' }), env })
      );

      const manifest = await json(
        await download.onRequestPost({ request: req({ dataset_slug: 'all-access-pass', grant_id: grant.grant_id }), env })
      );
      assert.equal(manifest.files.length, datasetsJson.datasets.length);
      assert.ok(manifest.files.some((f) => f.slug === OTHER));

      const anySlug = await download.onRequestPost({
        request: req({ dataset_slug: OTHER, grant_id: grant.grant_id }),
        env,
      });
      assert.equal(anySlug.status, 200);
    }
  );
});

await test('POST /api/download legacy direct Solana proof still works', async () => {
  const env = makeEnv();
  await withFetch([txRoute({ delta: PRICE[SLUG] })], async () => {
    const res = await download.onRequestPost({
      request: req({ dataset_slug: SLUG, payment_method: 'solana_spl', tx_signature: SIG }),
      env,
    });
    assert.equal(res.status, 200);
  });
});

await test('POST /api/download 404 when the R2 object is missing', async () => {
  const env = makeEnv({
    DATASET_BUCKET: { async get() { return null; } },
  });
  await withFetch([paypalTokenRoute, captureRoute({ value: PRICE[SLUG] })], async () => {
    const grant = await json(await paypalCapture.onRequestPost({ request: req({ order_id: 'ORDER-MISS', slug: SLUG }), env }));
    const res = await download.onRequestPost({ request: req({ dataset_slug: SLUG, grant_id: grant.grant_id }), env });
    assert.equal(res.status, 404);
    assert.equal((await json(res)).error, 'asset_unavailable');
  });
});

/* ---------------- summary ---------------- */
const failed = results.filter((r) => !r.ok);
console.log(`\n${results.length - failed.length} passed, ${failed.length} failed`);
if (failed.length) {
  for (const f of failed) console.error(`\nFAIL: ${f.name}\n${f.err.stack}`);
  process.exit(1);
}
