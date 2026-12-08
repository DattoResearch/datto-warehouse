/**
 * Datto Data Warehouse — Global Runtime Configuration
 */
export const DATTO_CONFIG = {
  BRAND_NAME: 'Datto Data Warehouse',
  SUPPORT_EMAIL: 'datto@dattodata.io',
  HUGGINGFACE_ORG_URL: 'https://huggingface.co/DattoResearch',

  // Merchant Solana Wallet Address (Verified Mainnet SPL USDT / USDC receiver)
  SOLANA_MERCHANT_WALLET: 'FsXedLffgBZuVdmPvbTZgPX8RtoFnpoAii9bEuxKtNBs',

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

  // Gumroad Store & Product Checkout URLs
  GUMROAD: {
    storeUrl: 'https://dattoresearch.gumroad.com',
    allAccessUrl: 'https://dattoresearch.gumroad.com',
    productUrls: {
      'web-ui-grounding-core': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'enterprise-saas-form-flows': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'botanical-leaf-health': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'cookie-consent-traps': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'verified-mcp-servers': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'spot-margin-volatility': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'mobile-viewport-gestures': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'industrial-pcb-defect-vision': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'multi-agent-browser-trajectories': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'defi-orderbook-microstructure': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'document-ocr-invoice-layout': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'autonomous-terminal-cli-traces': 'https://dattoresearch.gumroad.com/l/nxzllq',
      'all-access-pass': 'https://dattoresearch.gumroad.com',
    },
  },

  // Roadmap Live Harvest Progress
  ROADMAP: {
    liveDatasets: 535,
    targetDatasets: 1000,
    phase2Percent: 84,
    lastUpdatedLabel: 'Updated Weekly • Running 24/7',
  },
};
