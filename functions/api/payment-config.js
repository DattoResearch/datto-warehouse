/**
 * GET /api/payment-config — public, non-secret payment configuration for the checkout UI.
 */
import { jsonResponse, SOLANA_MINTS } from '../_lib/catalog.js';
import { paypalMode } from '../_lib/paypal.js';

export async function onRequestGet({ env }) {
  const mode = paypalMode(env);
  return jsonResponse({
    currency: 'USD',
    paypal_client_id: env.PAYPAL_CLIENT_ID || '',
    paypal_mode: mode,
    paypal_env: mode,
    paypal_enabled: Boolean(env.PAYPAL_CLIENT_ID && env.PAYPAL_SECRET),
    stripe_enabled: Boolean(env.STRIPE_SECRET_KEY),
    solana: {
      recipient: env.SOLANA_MERCHANT_WALLET || '',
      usdc_mint: SOLANA_MINTS.USDC,
      usdt_mint: SOLANA_MINTS.USDT,
      decimals: 6,
      chain: 'mainnet-beta',
      rpc_url: env.SOLANA_RPC_URL || 'https://solana-rpc.publicnode.com',
    },
  });
}
