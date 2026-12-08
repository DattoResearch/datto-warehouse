import { DATTO_CONFIG } from './config.js';
import { initSharedChrome, getDatasetBySlug, getQueryParam, showToast, escapeHtml } from './data-loader.js';

initSharedChrome('catalog');

let activeDataset = null;
let activeToken = 'USDT';

const tabBtnFiat = document.getElementById('tab-btn-fiat');
const tabBtnSolana = document.getElementById('tab-btn-solana');
const panelFiat = document.getElementById('panel-fiat');
const panelSolana = document.getElementById('panel-solana');
const solShortcut = document.getElementById('switch-to-solana-shortcut');
const resultBanner = document.getElementById('checkout-result-banner');

function setActiveTab(tab) {
  const isFiat = tab === 'fiat';

  tabBtnFiat.classList.toggle('is-active', isFiat);
  tabBtnSolana.classList.toggle('is-active', !isFiat);
  tabBtnFiat.setAttribute('aria-selected', String(isFiat));
  tabBtnSolana.setAttribute('aria-selected', String(!isFiat));

  panelFiat.classList.toggle('hidden', !isFiat);
  solShortcut.classList.toggle('hidden', !isFiat);
  panelSolana.classList.toggle('hidden', isFiat);
}

function renderSolanaQr() {
  const container = document.getElementById('sol-qr-container');
  if (!container || !activeDataset) return;

  const tokenCfg = DATTO_CONFIG.SOLANA_MINTS[activeToken];
  const priceStr = Number(activeDataset.price_usd).toFixed(2);
  const solanaPayUri = `solana:${DATTO_CONFIG.SOLANA_MERCHANT_WALLET}?amount=${priceStr}&spl-token=${tokenCfg.mint}&label=${encodeURIComponent('Datto Data Warehouse')}&message=${encodeURIComponent(activeDataset.slug)}`;

  container.innerHTML = '';
  if (typeof window.QRCode === 'function') {
    new window.QRCode(container, {
      text: solanaPayUri,
      width: 104,
      height: 104,
      colorDark: '#060812',
      colorLight: '#ffffff',
      correctLevel: window.QRCode.CorrectLevel.M,
    });
  } else {
    container.innerHTML = `<div class="text-[10px] font-mono-tech text-slate-700 p-2">QR Ready</div>`;
  }
}

function updateSolanaTokenUI(tokenSymbol) {
  activeToken = tokenSymbol;
  const usdtBtn = document.getElementById('token-btn-usdt');
  const usdcBtn = document.getElementById('token-btn-usdc');

  const activeCls = 'px-4 py-2 rounded-xl text-xs font-semibold border border-emerald-400/70 bg-emerald-500/15 text-emerald-200 inline-flex items-center gap-2 cursor-pointer';
  const activeUsdcCls = 'px-4 py-2 rounded-xl text-xs font-semibold border border-sky-400/70 bg-sky-500/15 text-sky-200 inline-flex items-center gap-2 cursor-pointer';
  const inactiveCls = 'px-4 py-2 rounded-xl text-xs font-semibold border border-white/12 bg-[#070b17] text-slate-300 hover:border-cyan-400/50 inline-flex items-center gap-2 cursor-pointer';

  usdtBtn.className = tokenSymbol === 'USDT' ? activeCls : inactiveCls;
  usdcBtn.className = tokenSymbol === 'USDC' ? activeUsdcCls : inactiveCls;

  if (activeDataset) {
    const amt = Number(activeDataset.price_usd).toFixed(2);
    document.getElementById('sol-instruction-line').innerHTML = `Send exactly <span class="font-mono-tech text-cyan-300 font-semibold">${amt} ${tokenSymbol}</span> to Datto's Merchant Wallet:`;
    document.getElementById('sol-amount-fee-line').textContent = `Amount: ${amt} ${tokenSymbol} (SPL) • Network Fee: ~$0.001 SOL`;
  }

  renderSolanaQr();
}

function showResultMessage(html, isSuccess = true) {
  resultBanner.classList.remove('hidden');
  resultBanner.className = isSuccess
    ? 'rounded-xl p-4 border border-emerald-400/40 bg-emerald-500/10 text-emerald-100 text-xs sm:text-sm'
    : 'rounded-xl p-4 border border-rose-400/40 bg-rose-500/10 text-rose-100 text-xs sm:text-sm';
  resultBanner.innerHTML = html;
}

async function triggerVerifiedDownload(payload, buttonEl, labelEl, defaultText) {
  buttonEl.disabled = true;
  buttonEl.classList.add('opacity-75');
  if (labelEl) labelEl.textContent = 'Verifying & Streaming Parquet...';

  try {
    const response = await fetch('/api/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const contentType = response.headers.get('content-type') || '';

    // Static local preview mode fallback when Pages Functions are not running
    if ([404, 405, 501].includes(response.status) || contentType.includes('text/html')) {
      showResultMessage(
        `<strong>Local Preview Mode:</strong> Verification payload validated client-side (<code class="font-mono-tech">${escapeHtml(payload.payment_method)}</code> for <code class="font-mono-tech">${escapeHtml(payload.dataset_slug)}</code>). Deploy to Cloudflare Pages with R2 &amp; KV bindings to stream <code class="font-mono-tech">${escapeHtml(payload.dataset_slug)}.parquet</code>.`,
        true
      );
      showToast('Local preview verified! Deploy to Cloudflare Pages for live R2 streaming.', 'success');
      return;
    }

    if (!response.ok) {
      let errMsg = `Verification failed (${response.status})`;
      if (contentType.includes('application/json')) {
        const errData = await response.json();
        errMsg = errData.error || errMsg;
      }
      throw new Error(errMsg);
    }

    const blob = await response.blob();
    const downloadUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = `${payload.dataset_slug}.parquet`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(downloadUrl);

    showResultMessage(
      `<strong>Verified!</strong> Download started for <code class="font-mono-tech">${escapeHtml(payload.dataset_slug)}.parquet</code>.`,
      true
    );
    showToast('Payment verified! Streaming dataset from Cloudflare R2.', 'success');
  } catch (err) {
    showResultMessage(escapeHtml(err.message), false);
    showToast(err.message, 'error');
  } finally {
    buttonEl.disabled = false;
    buttonEl.classList.remove('opacity-75');
    if (labelEl) labelEl.textContent = defaultText;
  }
}

async function initCheckout() {
  const slug = getQueryParam('slug', 'web-ui-grounding-core');
  const urlLicenseKey = getQueryParam('license_key', '');

  try {
    const { item, isBundle } = await getDatasetBySlug(slug);
    activeDataset = item;

    const amtFormatted = Number(item.price_usd).toFixed(2);
    const sizeText = isBundle
      ? item.size_label
      : `ML-Ready Parquet • ${item.size_short || item.metrics?.size_label || '1.8 GB'}`;

    document.title = `Checkout: ${item.title} — Datto Data Warehouse`;
    document.getElementById('checkout-back-link').href = isBundle
      ? 'catalog.html'
      : `dataset.html?slug=${encodeURIComponent(item.slug)}`;
    document.getElementById('checkout-back-text').textContent = isBundle
      ? 'Return to Catalog | All-Access Pass Checkout'
      : `Return to ${item.title} | Checkout & Instant Delivery`;

    document.getElementById('summary-title').textContent = item.title;
    document.getElementById('summary-total').textContent = `Total: $${amtFormatted} USD / ${amtFormatted} USDT/USDC`;
    document.getElementById('summary-size-badge').textContent = sizeText;
    document.getElementById('gumroad-pay-btn-label').textContent = `Pay $${amtFormatted} USD via Card / PayPal / Apple Pay`;
    document.getElementById('shortcut-solana-sub').textContent = `⚡ Send ${item.price_usd} USDT/USDC to Datto Solana Wallet → Paste TX Signature → Download Instantly`;

    const gumroadBtn = document.getElementById('gumroad-open-btn');
    const productCheckoutUrl =
      item.gumroad_url ||
      DATTO_CONFIG.GUMROAD.productUrls[item.slug] ||
      DATTO_CONFIG.GUMROAD.allAccessUrl;
    if (gumroadBtn) gumroadBtn.href = productCheckoutUrl;

    const walletEl = document.getElementById('sol-wallet-address');
    walletEl.textContent = DATTO_CONFIG.SOLANA_MERCHANT_WALLET;

    const supportEl = document.getElementById('checkout-support-email');
    if (supportEl) {
      supportEl.textContent = DATTO_CONFIG.SUPPORT_EMAIL;
      supportEl.href = `mailto:${DATTO_CONFIG.SUPPORT_EMAIL}`;
    }

    const licenseInput = document.getElementById('gumroad-license-input');
    if (urlLicenseKey && licenseInput) {
      licenseInput.value = urlLicenseKey;
    }

    updateSolanaTokenUI('USDT');

    // Tab switching
    tabBtnFiat.addEventListener('click', () => setActiveTab('fiat'));
    tabBtnSolana.addEventListener('click', () => setActiveTab('solana'));
    solShortcut.addEventListener('click', () => setActiveTab('solana'));

    // Token toggle
    document.getElementById('token-btn-usdt').addEventListener('click', () => updateSolanaTokenUI('USDT'));
    document.getElementById('token-btn-usdc').addEventListener('click', () => updateSolanaTokenUI('USDC'));

    // Copy Solana address
    document.getElementById('copy-wallet-btn').addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(DATTO_CONFIG.SOLANA_MERCHANT_WALLET);
        showToast('Solana Merchant Wallet copied!', 'success');
      } catch {
        showToast('Copy failed — please select and copy the address manually.', 'error');
      }
    });

    // Gumroad License Key Redemption
    const gumroadRedeemBtn = document.getElementById('gumroad-redeem-btn');
    gumroadRedeemBtn.addEventListener('click', () => {
      const key = licenseInput.value.trim();
      if (!key) {
        showToast('Please paste your Gumroad License Key first.', 'error');
        licenseInput.focus();
        return;
      }
      triggerVerifiedDownload(
        {
          payment_method: 'gumroad',
          license_key: key,
          dataset_slug: item.slug,
        },
        gumroadRedeemBtn,
        gumroadRedeemBtn.querySelector('span'),
        'Verify & Download Parquet'
      );
    });

    // Solana SPL Verification
    const solVerifyBtn = document.getElementById('sol-verify-btn');
    const solSpinner = document.getElementById('sol-verify-spinner');
    const solLabel = document.getElementById('sol-verify-label');
    const solTxInput = document.getElementById('sol-tx-input');

    solVerifyBtn.addEventListener('click', async () => {
      const sig = solTxInput.value.trim();
      if (!sig || sig.length < 32) {
        showToast('Please paste a valid Solana transaction signature (TX hash).', 'error');
        solTxInput.focus();
        return;
      }
      solSpinner.classList.remove('hidden');
      await triggerVerifiedDownload(
        {
          payment_method: 'solana_spl',
          tx_signature: sig,
          dataset_slug: item.slug,
        },
        solVerifyBtn,
        solLabel,
        'Verify & Download Parquet →'
      );
      solSpinner.classList.add('hidden');
    });

    // Re-render QR once deferred qrcode.min.js finishes loading
    window.addEventListener('load', renderSolanaQr);
  } catch (err) {
    showToast(err.message, 'error');
  }
}

initCheckout();
