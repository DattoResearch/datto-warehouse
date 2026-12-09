/**
 * Cloudflare Pages Function: POST /api/download
 * Verifies Gumroad License Key OR Solana SPL USDT/USDC TX -> Streams private R2 Parquet file.
 * Supports 4 live production datasets + All-Access Pass ($199) cross-slug unlock.
 */

const PRODUCT_CATALOG = Object.freeze({
  // 12 Computer Vision / Visual Grounding packs
  'web-ui-grounding-core': { priceUsd: 79, gumroadProductId: 'ZjwRWrAXgu53d_R9nBPn3g==', envKey: 'GUMROAD_PRODUCT_ID_001' },
  'cookie-consent-modal-traps': { priceUsd: 39, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_002' },
  'enterprise-saas-form-flows': { priceUsd: 89, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_005' },
  'devtools-terminal-ide-grounding': { priceUsd: 79, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_006' },
  'open-document-layout-tables': { priceUsd: 69, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_007' },
  'botanical-agricultural-leaf-vision': { priceUsd: 49, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_008' },
  'chart-plot-visual-qa-core': { priceUsd: 59, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_009' },
  'retail-shelf-packaging-ocr': { priceUsd: 69, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_010' },
  'mobile-app-screen-icon-grounding': { priceUsd: 59, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_011' },
  'invoice-receipt-document-parsing': { priceUsd: 69, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_012' },
  'architectural-floorplan-blueprint-cv': { priceUsd: 79, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_013' },
  'traffic-road-sign-urban-vision': { priceUsd: 69, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_014' },
  'code-diff-syntax-highlighting-vision': { priceUsd: 79, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_015' },
  'medical-lab-prescription-document-ocr': { priceUsd: 89, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_016' },
  'industrial-gauge-meter-telemetry-cv': { priceUsd: 69, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_017' },
  'scientific-diagram-flowchart-parsing': { priceUsd: 79, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_018' },
  'satellite-aerial-landuse-urban-grid': { priceUsd: 79, gumroadProductId: '', envKey: 'GUMROAD_PRODUCT_ID_019' },
  'all-access-pass': { priceUsd: 199, gumroadProductId: '', envKey: 'GUMROAD_ALL_ACCESS_PRODUCT_ID' },
});

const ACCEPTED_SOLANA_MINTS = new Map([
  ['Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB', 'USDT'],
  ['EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v', 'USDC'],
]);

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  });
}

function sanitizeSlug(rawSlug) {
  return String(rawSlug || '').replace(/[^a-zA-Z0-9_-]/g, '');
}

function parseTokenUiAmount(entry) {
  if (!entry || !entry.uiTokenAmount) return 0;
  if (typeof entry.uiTokenAmount.uiAmount === 'number') {
    return entry.uiTokenAmount.uiAmount;
  }
  const raw = Number(entry.uiTokenAmount.amount || 0);
  const decimals = Number(entry.uiTokenAmount.decimals ?? 6);
  return raw / Math.pow(10, decimals);
}

async function verifyGumroadLicense({ licenseKey, safeSlug, productMeta, env }) {
  const cleanKey = String(licenseKey || '').trim();
  if (!cleanKey || cleanKey.length < 8) {
    return { ok: false, status: 400, error: 'Invalid or missing Gumroad license key.' };
  }

  async function queryGumroad(productId) {
    const body = new URLSearchParams({
      product_id: productId,
      license_key: cleanKey,
      increment_uses_count: 'true',
    });

    const res = await fetch('https://api.gumroad.com/v2/licenses/verify', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: body.toString(),
    });

    const json = await res.json().catch(() => ({}));
    return { ok: res.ok && json.success === true, json };
  }

  const expectedProductId =
    (productMeta.envKey && env[productMeta.envKey]) || productMeta.gumroadProductId || '';

  let matchedAllAccess = false;
  let result = null;

  if (expectedProductId) {
    const primary = await queryGumroad(expectedProductId);
    if (primary.ok) {
      result = primary.json;
      if (safeSlug === 'all-access-pass') matchedAllAccess = true;
    }
  }

  if (!result && env.GUMROAD_ALL_ACCESS_PRODUCT_ID) {
    const bundle = await queryGumroad(String(env.GUMROAD_ALL_ACCESS_PRODUCT_ID));
    if (bundle.ok) {
      result = bundle.json;
      matchedAllAccess = true;
    }
  }

  if (!result) {
    return {
      ok: false,
      status: 403,
      error: expectedProductId
        ? 'Invalid or unrecognized Gumroad license key for this dataset.'
        : 'Gumroad checkout is not yet linked for this product; please use instant Solana USDT/USDC checkout or All-Access Pass.',
    };
  }

  const purchase = result.purchase || {};
  if (purchase.refunded === true || purchase.chargebacked === true) {
    return { ok: false, status: 403, error: 'This Gumroad license has been refunded or chargebacked.' };
  }

  const usesCount = Number(result.uses || 0);
  if (usesCount > 10) {
    return { ok: false, status: 403, error: 'License key download limit exceeded (max 10 downloads).' };
  }

  if (!matchedAllAccess && env.USED_TX_KV) {
    const kvKey = `gumroad:${cleanKey}`;
    const existingRaw = await env.USED_TX_KV.get(kvKey);
    if (existingRaw) {
      const existing = JSON.parse(existingRaw);
      if (!existing.all_access && existing.dataset_slug !== safeSlug) {
        return {
          ok: false,
          status: 403,
          error: `This single-dataset license key is already bound to "${existing.dataset_slug}".`,
        };
      }
    } else {
      await env.USED_TX_KV.put(
        kvKey,
        JSON.stringify({
          dataset_slug: safeSlug,
          all_access: safeSlug === 'all-access-pass',
          product_id: expectedProductId || null,
          claimed_at: new Date().toISOString(),
        })
      );
    }
  }

  return { ok: true };
}

async function verifySolanaSpl({ txSignature, safeSlug, expectedPriceUsd, env }) {
  const cleanSig = String(txSignature || '')
    .trim()
    .replace(/[^1-9A-HJ-NP-Za-km-z]/g, '');

  if (!cleanSig || cleanSig.length < 32) {
    return { ok: false, status: 400, error: 'Invalid Solana transaction signature format.' };
  }

  if (!env.SOLANA_MERCHANT_WALLET) {
    return { ok: false, status: 500, error: 'Server misconfiguration: SOLANA_MERCHANT_WALLET not set.' };
  }

  const kvKey = `sol:${cleanSig}`;
  if (env.USED_TX_KV) {
    const existingRaw = await env.USED_TX_KV.get(kvKey);
    if (existingRaw) {
      const existing = JSON.parse(existingRaw);
      if (existing.all_access === true || existing.dataset_slug === safeSlug) {
        return { ok: true, reDownload: true };
      }
      return {
        ok: false,
        status: 403,
        error: `Transaction signature already redeemed for "${existing.dataset_slug}".`,
      };
    }
  }

  const rpcCandidates = Array.from(
    new Set(
      [env.SOLANA_RPC_URL, 'https://solana-rpc.publicnode.com', 'https://api.mainnet-beta.solana.com'].filter(Boolean)
    )
  );

  let rpcJson = null;
  const rpcErrors = [];
  for (const rpcUrl of rpcCandidates) {
    try {
      const rpcRes = await fetch(rpcUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          jsonrpc: '2.0',
          id: 1,
          method: 'getTransaction',
          params: [
            cleanSig,
            {
              encoding: 'jsonParsed',
              commitment: 'confirmed',
              maxSupportedTransactionVersion: 0,
            },
          ],
        }),
      });
      if (!rpcRes.ok) {
        rpcErrors.push(`${rpcUrl}:${rpcRes.status}`);
        continue;
      }
      const parsed = await rpcRes.json();
      if (parsed && parsed.error) {
        if (parsed.error.code === -32602) {
          return { ok: false, status: 400, error: 'Invalid Solana transaction signature.' };
        }
        rpcErrors.push(`${rpcUrl}:rpc_${parsed.error.code}`);
        continue;
      }
      if (parsed) {
        rpcJson = parsed;
        break;
      }
    } catch (e) {
      rpcErrors.push(`${rpcUrl}:exc_${String(e?.message || e).slice(0, 40)}`);
    }
  }

  if (!rpcJson) {
    return { ok: false, status: 502, error: `Failed to reach Solana RPC node (${rpcErrors.join(', ')}).` };
  }
  const tx = rpcJson?.result;
  if (!tx || !tx.meta) {
    return {
      ok: false,
      status: 404,
      error: 'Transaction not found or not yet confirmed on Solana Mainnet. Wait a few seconds and retry.',
    };
  }

  if (tx.meta.err !== null) {
    return { ok: false, status: 403, error: 'On-chain transaction failed execution (tx.meta.err !== null).' };
  }

  const preBalances = tx.meta.preTokenBalances || [];
  const postBalances = tx.meta.postTokenBalances || [];
  const preMap = new Map();

  for (const pre of preBalances) {
    if (pre.owner === env.SOLANA_MERCHANT_WALLET && ACCEPTED_SOLANA_MINTS.has(pre.mint)) {
      preMap.set(`${pre.accountIndex}:${pre.mint}`, parseTokenUiAmount(pre));
    }
  }

  let receivedAmount = 0;
  let matchedToken = null;

  for (const post of postBalances) {
    if (post.owner === env.SOLANA_MERCHANT_WALLET && ACCEPTED_SOLANA_MINTS.has(post.mint)) {
      const preAmt = preMap.get(`${post.accountIndex}:${post.mint}`) || 0;
      const postAmt = parseTokenUiAmount(post);
      const delta = postAmt - preAmt;
      if (delta > 0) {
        receivedAmount += delta;
        matchedToken = ACCEPTED_SOLANA_MINTS.get(post.mint);
      }
    }
  }

  if (receivedAmount + 0.01 < expectedPriceUsd) {
    return {
      ok: false,
      status: 403,
      error: `Insufficient SPL transfer to merchant wallet. Expected $${expectedPriceUsd.toFixed(2)}, received ${receivedAmount.toFixed(4)} ${matchedToken || 'USD'}.`,
    };
  }

  const isAllAccessTx = safeSlug === 'all-access-pass' || receivedAmount + 0.01 >= PRODUCT_CATALOG['all-access-pass'].priceUsd;

  if (env.USED_TX_KV) {
    await env.USED_TX_KV.put(
      kvKey,
      JSON.stringify({
        dataset_slug: safeSlug,
        all_access: isAllAccessTx,
        amount_usd: Number(receivedAmount.toFixed(6)),
        token: matchedToken,
        claimed_at: new Date().toISOString(),
      })
    );
  }

  return { ok: true };
}

export async function onRequestPost(context) {
  const { request, env } = context;

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ error: 'Invalid JSON request body.' }, 400);
  }

  const safeSlug = sanitizeSlug(body.dataset_slug);
  if (!safeSlug || !(safeSlug in PRODUCT_CATALOG)) {
    return jsonResponse({ error: 'Unknown or invalid dataset_slug.' }, 404);
  }

  const product = PRODUCT_CATALOG[safeSlug];
  const paymentMethod = body.payment_method;

  let verification;
  if (paymentMethod === 'gumroad') {
    verification = await verifyGumroadLicense({
      licenseKey: body.license_key,
      safeSlug,
      productMeta: product,
      env,
    });
  } else if (paymentMethod === 'solana_spl') {
    verification = await verifySolanaSpl({
      txSignature: body.tx_signature,
      safeSlug,
      expectedPriceUsd: product.priceUsd,
      env,
    });
  } else {
    return jsonResponse({ error: 'Unsupported payment_method. Use "gumroad" or "solana_spl".' }, 400);
  }

  if (!verification.ok) {
    return jsonResponse({ error: verification.error }, verification.status || 403);
  }

  if (!env.DATASET_BUCKET) {
    return jsonResponse({ error: 'Server misconfiguration: DATASET_BUCKET R2 binding missing.' }, 500);
  }

  const objectKey = `${safeSlug}.parquet`;
  const r2Object = await env.DATASET_BUCKET.get(objectKey);

  if (!r2Object) {
    return jsonResponse(
      { error: `Verified payment, but "${objectKey}" is not yet uploaded to R2 bucket.` },
      404
    );
  }

  const headers = new Headers();
  headers.set('Content-Type', 'application/octet-stream');
  headers.set('Content-Disposition', `attachment; filename="${objectKey}"`);
  headers.set('Cache-Control', 'private, no-store');
  if (typeof r2Object.size === 'number') {
    headers.set('Content-Length', String(r2Object.size));
  }

  return new Response(r2Object.body, {
    status: 200,
    headers,
  });
}
