/**
 * Cloudflare Pages Function: GET /api/check-solana-ref?ref=<base58_pubkey>
 * Polls Solana Mainnet RPC getSignaturesForAddress for an ephemeral Solana Pay reference key.
 */

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  });
}

export async function onRequestGet(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const ref = String(url.searchParams.get('ref') || '').trim();

  if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(ref)) {
    return jsonResponse({ found: false, error: 'Invalid Base58 Solana reference public key.' }, 400);
  }

  const rpcUrl = env.SOLANA_RPC_URL || 'https://api.mainnet-beta.solana.com';
  try {
    const rpcRes = await fetch(rpcUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        jsonrpc: '2.0',
        id: 1,
        method: 'getSignaturesForAddress',
        params: [
          ref,
          {
            limit: 5,
            commitment: 'confirmed',
          },
        ],
      }),
    });

    if (!rpcRes.ok) {
      return jsonResponse({ found: false, error: 'Solana RPC unavailable.' }, 502);
    }

    const rpcJson = await rpcRes.json();
    const list = Array.isArray(rpcJson?.result) ? rpcJson.result : [];
    const confirmed = list.find((item) => item && item.err === null && item.signature);

    if (confirmed) {
      return jsonResponse({
        found: true,
        signature: confirmed.signature,
        slot: confirmed.slot ?? null,
      });
    }

    return jsonResponse({ found: false });
  } catch {
    return jsonResponse({ found: false, error: 'Failed to query Solana RPC.' }, 502);
  }
}
