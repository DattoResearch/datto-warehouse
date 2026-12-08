/**
 * V4 unit tests for the Datto Cloudflare Functions.
 *
 * Runs in plain Node (>=20) with Web APIs only — no wrangler needed:
 *   node tests/test_v4_suite.mjs
 */

import { onRequestPost as downloadHandler } from '../functions/api/download.js';
import { onRequestGet as checkRefHandler } from '../functions/api/check-solana-ref.js';

let pass = 0;
const failures = [];

function check(name, cond, detail = '') {
  if (cond) {
    pass += 1;
    console.log(`  ok   ${name}`);
  } else {
    failures.push(`${name} ${detail}`);
    console.log(`  FAIL ${name} ${detail}`);
  }
}

function makeKV(seed = {}) {
  const store = new Map(Object.entries(seed));
  return {
    store,
    async get(k) {
      return store.has(k) ? store.get(k) : null;
    },
    async put(k, v) {
      store.set(k, v);
    },
  };
}

const USDC = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v';
const USDT = 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB';
const MERCHANT = 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs';

function makeBucket(bytes = new Uint8Array([80, 65, 82, 49])) {
  return {
    async get(key) {
      if (key === '__missing__.parquet') return null;
      return { size: bytes.length, body: bytes };
    },
  };
}

function baseEnv(overrides = {}) {
  return {
    USED_TX_KV: makeKV(),
    DATASET_BUCKET: makeBucket(),
    SOLANA_MERCHANT_WALLET: MERCHANT,
    SOLANA_RPC_URL: 'https://solana-rpc.publicnode.com',
    GUMROAD_PRODUCT_ID_001: 'ZjwRWrAXgu53d_R9nBPn3g==',
    GUMROAD_ALL_ACCESS_PRODUCT_ID: 'ALLACCESS==',
    ...overrides,
  };
}

function req(body) {
  return new Request('https://datto-warehouse.pages.dev/api/download', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });
}

/** Stub global fetch for Gumroad + Solana RPC. */
function stubFetch({ gumroadOk = true, refunded = false, chargebacked = false, uses = 1, solanaDelta = 79, solanaMint = USDC, rpcError = null, txFound = true } = {}) {
  globalThis.fetch = async (url, init = {}) => {
    const u = String(url);
    if (u.includes('api.gumroad.com')) {
      return new Response(
        JSON.stringify({
          success: gumroadOk,
          uses,
          purchase: { refunded, chargebacked, email: 'buyer@example.com' },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );
    }
    if (u.includes('solana')) {
      if (rpcError) {
        return new Response(JSON.stringify({ jsonrpc: '2.0', error: rpcError }), { status: 200 });
      }
      const result = txFound
        ? {
            slot: 1,
            meta: {
              err: null,
              preTokenBalances: [{ accountIndex: 2, mint: solanaMint, owner: MERCHANT, uiTokenAmount: { amount: '0', decimals: 6 } }],
              postTokenBalances: [
                {
                  accountIndex: 2,
                  mint: solanaMint,
                  owner: MERCHANT,
                  uiTokenAmount: { amount: String(Math.round(solanaDelta * 1e6)), decimals: 6 },
                },
              ],
            },
          }
        : null;
      return new Response(JSON.stringify({ jsonrpc: '2.0', id: 1, result }), { status: 200 });
    }
    throw new Error(`unexpected fetch ${u}`);
  };
}

async function run() {
  console.log('\n/api/download');

  stubFetch();
  let res = await downloadHandler({
    request: req({ dataset_slug: 'not-a-real-slug', payment_method: 'gumroad', license_key: 'ABC12345' }),
    env: baseEnv(),
  });
  check('unknown slug -> 404', res.status === 404);

  res = await downloadHandler({ request: req('{not json'), env: baseEnv() });
  check('invalid JSON -> 400', res.status === 400);

  stubFetch();
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'gumroad', license_key: 'VALIDKEY-1234' }),
    env: baseEnv(),
  });
  check('gumroad valid -> 200', res.status === 200, `got ${res.status}`);
  check('gumroad valid -> attachment header', (res.headers.get('content-disposition') || '').includes('.parquet'));

  stubFetch({ refunded: true });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'gumroad', license_key: 'REFUNDED-1234' }),
    env: baseEnv(),
  });
  check('gumroad refunded -> 403', res.status === 403);

  stubFetch({ chargebacked: true });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'gumroad', license_key: 'CHARGEBACK-1234' }),
    env: baseEnv(),
  });
  check('gumroad chargebacked -> 403', res.status === 403);

  stubFetch({ uses: 99 });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'gumroad', license_key: 'OVERUSED-1234' }),
    env: baseEnv(),
  });
  check('gumroad uses>10 -> 403', res.status === 403);

  stubFetch({ gumroadOk: false });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'gumroad', license_key: 'BADKEY-1234' }),
    env: baseEnv(),
  });
  check('gumroad invalid key -> 403', res.status === 403);

  const sig = '5'.repeat(64);
  stubFetch({ solanaDelta: 79 });
  const envSol = baseEnv();
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'solana_spl', tx_signature: sig }),
    env: envSol,
  });
  check('solana USDC full price -> 200', res.status === 200, `got ${res.status}`);

  stubFetch({ solanaDelta: 79 });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'solana_spl', tx_signature: sig }),
    env: baseEnv(),
  });
  check('solana re-download same slug -> 200', res.status === 200, `got ${res.status}`);

  stubFetch({ solanaDelta: 79 });
  res = await downloadHandler({
    request: req({ dataset_slug: 'cookie-consent-modal-traps', payment_method: 'solana_spl', tx_signature: sig }),
    env: baseEnv({ USED_TX_KV: makeKV({ [`sol:${sig}`]: JSON.stringify({ dataset_slug: 'web-ui-grounding-core', all_access: false }) }) }),
  });
  check('solana replay for other slug -> 403', res.status === 403);

  stubFetch({ solanaDelta: 79 });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'solana_spl', tx_signature: sig }),
    env: baseEnv({ USED_TX_KV: makeKV({ [`sol:${sig}`]: JSON.stringify({ dataset_slug: 'all-access-pass', all_access: true }) }) }),
  });
  check('all-access tx unlocks any slug -> 200', res.status === 200);

  stubFetch({ solanaDelta: 5 });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'solana_spl', tx_signature: '7'.repeat(64) }),
    env: baseEnv(),
  });
  check('solana underpay -> 403', res.status === 403);

  stubFetch({ solanaDelta: 79, solanaMint: USDT });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'solana_spl', tx_signature: '8'.repeat(64) }),
    env: baseEnv(),
  });
  check('solana USDT accepted -> 200', res.status === 200);

  stubFetch({ rpcError: { code: -32602, message: 'invalid params' } });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'solana_spl', tx_signature: '9'.repeat(64) }),
    env: baseEnv(),
  });
  check('solana RPC -32602 -> 400', res.status === 400, `got ${res.status}`);

  stubFetch({ txFound: false });
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'solana_spl', tx_signature: 'A'.repeat(64) }),
    env: baseEnv(),
  });
  check('solana tx not found -> 404', res.status === 404, `got ${res.status}`);

  res = await downloadHandler({
    request: req({ dataset_slug: '../../etc/passwd', payment_method: 'gumroad', license_key: 'VALIDKEY-1234' }),
    env: baseEnv(),
  });
  check('path traversal -> 404', res.status === 404, `got ${res.status}`);

  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'paypal', license_key: 'x' }),
    env: baseEnv(),
  });
  check('unsupported payment_method -> 400', res.status === 400);

  stubFetch();
  res = await downloadHandler({
    request: req({ dataset_slug: 'web-ui-grounding-core', payment_method: 'gumroad', license_key: 'VALIDKEY-1234' }),
    env: baseEnv({ DATASET_BUCKET: null }),
  });
  check('missing R2 binding -> 500', res.status === 500);

  console.log('\n/api/check-solana-ref');
  const getReq = (ref) => new Request(`https://datto-warehouse.pages.dev/api/check-solana-ref?ref=${ref}`);

  stubFetch();
  res = await checkRefHandler({ request: getReq('not-base58!!'), env: baseEnv() });
  check('invalid ref -> 400', res.status === 400);

  globalThis.fetch = async () =>
    new Response(JSON.stringify({ jsonrpc: '2.0', id: 1, result: [{ signature: 'sig1', slot: 42, err: null }] }), { status: 200 });
  res = await checkRefHandler({ request: getReq('5'.repeat(44)), env: baseEnv() });
  const body = await res.json();
  check('confirmed signature -> found', res.status === 200 && body.found === true && body.signature === 'sig1');

  globalThis.fetch = async () => new Response(JSON.stringify({ jsonrpc: '2.0', id: 1, result: [] }), { status: 200 });
  res = await checkRefHandler({ request: getReq('5'.repeat(44)), env: baseEnv() });
  const body2 = await res.json();
  check('no signature -> found false', res.status === 200 && body2.found === false);

  console.log(`\n${pass} passed, ${failures.length} failed`);
  if (failures.length) {
    for (const f of failures) console.log(` - ${f}`);
    process.exit(1);
  }
}

run().catch((err) => {
  console.error('suite crashed:', err);
  process.exit(1);
});
