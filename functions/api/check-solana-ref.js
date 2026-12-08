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

async function querySolanaRpcWithFallback(env, payload) {
  const candidates = Array.from(
    new Set(
      [env.SOLANA_RPC_URL, 'https://solana-rpc.publicnode.com', 'https://api.mainnet-beta.solana.com'].filter(Boolean)
    )
  );

  for (const rpcUrl of candidates) {
    try {
      const res = await fetch(rpcUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'User-Agent': 'datto-warehouse-cf-pages/2.0',
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) continue;
      const json = await res.json();
      if (json && !json.error) return json;
    } catch {
      // Try next RPC candidate
    }
  }
  return null;
}

export async function onRequestGet(context) {
  const { request, env } = context;
  const url = new URL(request.url);
  const ref = String(url.searchParams.get('ref') || '').trim();

  if (!/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(ref)) {
    return jsonResponse({ found: false, error: 'Invalid Base58 Solana reference public key.' }, 400);
  }

  const rpcJson = await querySolanaRpcWithFallback(env, {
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
  });

  if (!rpcJson) {
    return jsonResponse({ found: false, error: 'Solana RPC unavailable.' }, 502);
  }

  const list = Array.isArray(rpcJson.result) ? rpcJson.result : [];
  const confirmed = list.find((item) => item && item.err === null && item.signature);

  if (confirmed) {
    return jsonResponse({
      found: true,
      signature: confirmed.signature,
      slot: confirmed.slot ?? null,
    });
  }

  return jsonResponse({ found: false });
}
