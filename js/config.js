/**
 * Datto Data Warehouse — Global Runtime Configuration
 */
export const DATTO_CONFIG = {
  BRAND_NAME: 'Datto Data Warehouse',
  SUPPORT_EMAIL: 'datto@dattodata.io',
  HUGGINGFACE_ORG_URL: 'https://huggingface.co/DattoResearch',

  // Merchant Solana Wallet Address (Verified Mainnet SPL USDT / USDC receiver)
  SOLANA_MERCHANT_WALLET: 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs',
  SOLANA_RPC_URL: 'https://solana-rpc.publicnode.com',

  // Official Solana Mainnet SPL Token Mints (do not change)
  SOLANA_MINTS: {
    USDT: {
      symbol: 'USDT',
      label: 'USDT (Solana SPL)',
      mint: 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',
      decimals: 6,
    },
    USDC: {
      symbol: 'USDC',
      label: 'USDC (Solana SPL)',
      mint: 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
      decimals: 6,
    },
  },

  // Payment rails (all hosted on this site; no third-party storefront)
  PAYMENTS: {
    configEndpoint: '/api/payment-config',
    paypalCreate: '/api/paypal/create-order',
    paypalCapture: '/api/paypal/capture-order',
    stripeCreate: '/api/stripe/create-session',
    stripeVerify: '/api/stripe/verify-session',
    solanaVerify: '/api/solana/verify-payment',
    download: '/api/download',
  },

  // Roadmap Target (live count computed dynamically from data/datasets.json)
  ROADMAP: {
    targetDatasets: 1000,
    phase2Percent: 35,
    lastUpdatedLabel: 'Updated Live • Open Pipeline',
  },
};
