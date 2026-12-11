/**
 * Unit tests for functions/_lib/email_brevo.js and the PayPal env guard.
 * Run: node tests/test_brevo_email.mjs
 *
 * No network: global fetch is stubbed for every assertion.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const email = await import(join(root, 'functions/_lib/email_brevo.js'));
const paypal = await import(join(root, 'functions/_lib/paypal.js'));
const paymentConfig = await import(join(root, 'functions/api/payment-config.js'));
const requestDataset = await import(join(root, 'functions/api/request-dataset.js'));

let passed = 0;
let failed = 0;
async function test(name, fn) {
  try {
    await fn();
    passed += 1;
    console.log(`  ✓ ${name}`);
  } catch (err) {
    failed += 1;
    console.error(`  ✗ ${name}\n    ${err.message}`);
  }
}

async function withFetch(routes, fn) {
  const original = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    const u = String(url);
    calls.push({ url: u, init });
    for (const [match, handler] of routes) {
      if (u.includes(match)) {
        const out = await handler(u, init);
        if (out instanceof Response) return out;
        const status = typeof out?.__status === 'number' ? out.__status : 200;
        return new Response(JSON.stringify(out ?? {}), { status });
      }
    }
    throw new Error(`unmocked fetch: ${u}`);
  };
  try {
    return await fn(calls);
  } finally {
    globalThis.fetch = original;
  }
}

function makeEnv(overrides = {}) {
  return {
    BREVO_API_KEY: 'test-api-key',
    BREVO_FROM_EMAIL: 'research@example.com',
    BREVO_FROM_NAME: 'Datto Research',
    ...overrides,
  };
}

const PRODUCT = { slug: 'web-ui-grounding-core', title: 'Web UI Grounding Core' };
const MANIFEST = {
  slug: PRODUCT.slug,
  bytes: 53846830,
  sha256: 'd36b60356ca9a4718be4db08c7c55f4781cea35a9c18b05a23ac2e9a8a75e892',
};

console.log('\nDatto Brevo email + PayPal guard suite\n');

await test('unconfigured → skipped, fetch is never called', async () => {
  await withFetch([], async (calls) => {
    const res = await email.sendEmail({}, { to: 'buyer@example.com', subject: 'x', htmlContent: 'x' });
    assert.equal(res.ok, false);
    assert.equal(res.skipped, true);
    assert.equal(calls.length, 0);
  });
});

await test('sendEmail posts the exact Brevo payload and never logs the key', async () => {
  await withFetch(
    [
      [
        '/v3/smtp/email',
        (url, init) => {
          assert.equal(init.method, 'POST');
          assert.equal(init.headers['api-key'], 'test-api-key');
          const body = JSON.parse(init.body);
          assert.deepEqual(body.sender, { email: 'research@example.com', name: 'Datto Research' });
          assert.equal(body.to[0].email, 'buyer@example.com');
          assert.equal(body.subject, 'Hello');
          assert.match(body.htmlContent, /<b>hi<\/b>/);
          assert.match(body.textContent, /hi/);
          assert.deepEqual(body.tags, ['order-receipt']);
          assert.ok(!JSON.stringify(body).includes('test-api-key'));
          return { messageId: '<msg-1@brevo>' };
        },
      ],
    ],
    async () => {
      const res = await email.sendEmail(makeEnv(), {
        to: 'buyer@example.com',
        subject: 'Hello',
        htmlContent: '<b>hi</b>',
        textContent: 'hi',
        tags: ['order-receipt'],
      });
      assert.equal(res.ok, true);
      assert.equal(res.message_id, '<msg-1@brevo>');
    }
  );
});

await test('provider error is returned, never thrown', async () => {
  await withFetch([['/v3/smtp/email', () => ({ __status: 500, message: 'upstream' })]], async () => {
    const res = await email.sendEmail(makeEnv(), { to: 'b@example.com', subject: 's', htmlContent: 'h' });
    assert.equal(res.ok, false);
    assert.equal(res.status, 500);
    assert.equal(res.error, 'email_provider_error');
  });
});

await test('network failure is swallowed', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => {
    throw new Error('ECONNRESET');
  };
  try {
    const res = await email.sendEmail(makeEnv(), { to: 'b@example.com', subject: 's', htmlContent: 'h' });
    assert.equal(res.ok, false);
    assert.equal(res.error, 'email_delivery_failed');
  } finally {
    globalThis.fetch = original;
  }
});

await test('sendOrderReceipt includes grant, size, SHA-256 and the CLI command', async () => {
  await withFetch(
    [
      [`/data/companions/${PRODUCT.slug}.manifest.json`, () => MANIFEST],
      [
        '/v3/smtp/email',
        (url, init) => {
          const body = JSON.parse(init.body);
          assert.match(body.textContent, /datto pull web-ui-grounding-core --grant g{8}/);
          assert.match(body.textContent, /53\.8 MB/);
          assert.match(body.textContent, /d36b60356ca9a4718be4db08c7c55f4781cea35a9c18b05a23ac2e9a8a75e892/);
          assert.match(body.htmlContent, /checkout\.html\?slug=web-ui-grounding-core/);
          assert.ok(!body.htmlContent.includes('test-api-key'));
          return { messageId: 'm2' };
        },
      ],
    ],
    async (calls) => {
      const res = await email.sendOrderReceipt(makeEnv(), {
        to: 'buyer@example.com',
        product: PRODUCT,
        grantId: 'g'.repeat(8) + '0'.repeat(56),
        origin: 'https://datto-warehouse.pages.dev',
        method: 'paypal',
      });
      assert.equal(res.ok, true);
      assert.equal(calls.length, 2);
    }
  );
});

await test('sendOrderReceipt without a recipient is a no-op', async () => {
  await withFetch([], async (calls) => {
    const res = await email.sendOrderReceipt(makeEnv(), { to: '', product: PRODUCT, grantId: 'x' });
    assert.equal(res.skipped, true);
    assert.equal(res.reason, 'no_recipient');
    assert.equal(calls.length, 0);
  });
});

await test('ticket confirmation carries the ticket id and no secret', async () => {
  await withFetch(
    [
      [
        '/v3/smtp/email',
        (url, init) => {
          const body = JSON.parse(init.body);
          assert.match(body.subject, /req:123/);
          assert.match(body.textContent, /req:123/);
          assert.match(body.htmlContent, /req:123/);
          assert.ok(!JSON.stringify(body).includes('test-api-key'));
          return { messageId: 'm3' };
        },
      ],
    ],
    async () => {
      const res = await email.sendTicketConfirmation(makeEnv(), {
        to: 'buyer@example.com',
        ticketId: 'req:123',
        domain: 'retail shelves',
        formats: 'parquet',
      });
      assert.equal(res.ok, true);
    }
  );
});

await test('fireAndForget uses ctx.waitUntil when available', async () => {
  let scheduled = null;
  email.fireAndForget({ waitUntil: (p) => (scheduled = p) }, Promise.resolve('ok'));
  assert.ok(scheduled instanceof Promise);
  assert.equal(await scheduled, 'ok');
});

await test('request-dataset still returns 200 when Brevo returns 500', async () => {
  const kv = {
    store: new Map(),
    async get(k) {
      return this.store.get(k) ?? null;
    },
    async put(k, v) {
      this.store.set(k, v);
    },
  };
  await withFetch([['/v3/smtp/email', () => ({ __status: 500 })]], async () => {
    const request = new Request('https://datto-warehouse.pages.dev/api/request-dataset', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': '203.0.113.9' },
      body: JSON.stringify({ domain: 'shelves', formats: 'parquet', contact: 'buyer@example.com' }),
    });
    let scheduled = null;
    const res = await requestDataset.onRequestPost({
      request,
      env: { USED_TX_KV: kv, ...makeEnv() },
      ctx: { waitUntil: (p) => (scheduled = p) },
    });
    assert.equal(res.status, 200);
    const body = await res.json();
    assert.equal(body.ok, true);
    assert.ok(scheduled instanceof Promise);
    await scheduled; // must resolve even though Brevo failed
  });
});

await test('PayPal env guard: PAYPAL_ENV wins over legacy PAYPAL_MODE', () => {
  assert.equal(paypal.paypalMode({ PAYPAL_ENV: 'sandbox', PAYPAL_MODE: 'live' }), 'sandbox');
  assert.equal(paypal.paypalMode({ PAYPAL_ENV: 'live', PAYPAL_MODE: 'sandbox' }), 'live');
  assert.equal(paypal.paypalMode({ PAYPAL_MODE: 'sandbox' }), 'sandbox');
  assert.equal(paypal.paypalMode({ PAYPAL_MODE: 'nonsense' }), 'live');
  assert.equal(paypal.paypalBase({ PAYPAL_ENV: 'sandbox' }), 'https://api-m.sandbox.paypal.com');
  assert.equal(paypal.paypalBase({ PAYPAL_ENV: 'live' }), 'https://api-m.paypal.com');
});

await test('payment-config exposes paypal_env and never a secret', async () => {
  const res = await paymentConfig.onRequestGet({
    env: { PAYPAL_ENV: 'sandbox', PAYPAL_CLIENT_ID: 'cid', PAYPAL_SECRET: 'shh', SOLANA_MERCHANT_WALLET: 'w' },
  });
  const body = await res.json();
  assert.equal(body.paypal_mode, 'sandbox');
  assert.equal(body.paypal_env, 'sandbox');
  assert.equal(body.paypal_enabled, true);
  assert.ok(!('PAYPAL_SECRET' in body));
  assert.ok(!JSON.stringify(body).includes('shh'));
});

await test('bundle receipt lists every unlocked slug and a pull command', () => {
  const product = { slug: 'bundle-digital-agents', title: 'Digital Agents Bundle', included_slugs: ['a-pack', 'b-pack'] };
  const text = email.orderReceiptText({ product, grantId: 'grant-123', manifest: null, origin: 'https://datto.test' });
  assert.ok(text.includes('a-pack'));
  assert.ok(text.includes('b-pack'));
  assert.ok(text.includes('datto pull a-pack --grant grant-123'));
  assert.ok(text.includes('datto pull b-pack --grant grant-123'));
  const html = email.orderReceiptHtml({ product, grantId: 'grant-123', manifest: null, origin: 'https://datto.test' });
  assert.ok(html.includes('a-pack'));
  assert.ok(html.includes('datto pull b-pack --grant grant-123'));
});

console.log(`\n${passed} passed, ${failed} failed\n`);
process.exit(failed === 0 ? 0 : 1);
