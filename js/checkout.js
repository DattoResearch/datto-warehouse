import { DATTO_CONFIG } from './config.js';
import { initSharedChrome, getDatasetBySlug, getQueryParam, showToast, escapeHtml } from './data-loader.js';

initSharedChrome('catalog');

const TOKEN_PROGRAM_ID_STR = 'TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA';
const ASSOCIATED_TOKEN_PROGRAM_ID_STR = 'ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL';
const SYSTEM_PROGRAM_ID_STR = '11111111111111111111111111111111';

let activeDataset = null;
let activeToken = 'USDT';
let activeTab = 'fiat';
let ephemeralReferenceBase58 = '';
let referencePollTimer = null;
let referenceMatched = false;

const tabBtnFiat = document.getElementById('tab-btn-fiat');
const tabBtnSolana = document.getElementById('tab-btn-solana');
const panelFiat = document.getElementById('panel-fiat');
const panelSolana = document.getElementById('panel-solana');
const solShortcut = document.getElementById('switch-to-solana-shortcut');
const resultBanner = document.getElementById('checkout-result-banner');

function generateRandomBase58Ref() {
  if (window.solanaWeb3 && window.solanaWeb3.Keypair) {
    return window.solanaWeb3.Keypair.generate().publicKey.toBase58();
  }
  const alphabet = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  let out = '';
  for (let i = 0; i < 44; i++) {
    out += alphabet[bytes[i % 32] % alphabet.length];
  }
  return out;
}

function getInjectedSolanaProvider() {
  if (window.phantom && window.phantom.solana && window.phantom.solana.isPhantom) {
    return window.phantom.solana;
  }
  if (window.solflare && window.solflare.isSolflare) {
    return window.solflare;
  }
  if (window.backpack && window.backpack.solana) {
    return window.backpack.solana;
  }
  if (window.solana) {
    return window.solana;
  }
  return null;
}

function deriveAssociatedTokenAddress(web3, ownerPubkey, mintPubkey) {
  const tokenProgram = new web3.PublicKey(TOKEN_PROGRAM_ID_STR);
  const assocProgram = new web3.PublicKey(ASSOCIATED_TOKEN_PROGRAM_ID_STR);
  const [ata] = web3.PublicKey.findProgramAddressSync(
    [ownerPubkey.toBytes(), tokenProgram.toBytes(), mintPubkey.toBytes()],
    assocProgram
  );
  return ata;
}

function uint64ToLeBytes(amountBigInt) {
  const bytes = new Uint8Array(8);
  let val = BigInt(amountBigInt);
  for (let i = 0; i < 8; i++) {
    bytes[i] = Number(val & 0xffn);
    val >>= 8n;
  }
  return bytes;
}

function setActiveTab(tab) {
  activeTab = tab;
  const isFiat = tab === 'fiat';

  tabBtnFiat.classList.toggle('is-active', isFiat);
  tabBtnSolana.classList.toggle('is-active', !isFiat);
  tabBtnFiat.setAttribute('aria-selected', String(isFiat));
  tabBtnSolana.setAttribute('aria-selected', String(!isFiat));

  panelFiat.classList.toggle('hidden', !isFiat);
  solShortcut.classList.toggle('hidden', !isFiat);
  panelSolana.classList.toggle('hidden', isFiat);

  if (!isFiat) {
    renderSolanaQr();
    startReferencePolling();
  } else {
    stopReferencePolling();
  }
}

function renderSolanaQr() {
  const container = document.getElementById('sol-qr-container');
  if (!container || !activeDataset) return;

  if (!ephemeralReferenceBase58) {
    ephemeralReferenceBase58 = generateRandomBase58Ref();
  }

  const refShort = document.getElementById('sol-ref-short');
  if (refShort) {
    refShort.textContent = `Ref: ${ephemeralReferenceBase58.slice(0, 6)}...${ephemeralReferenceBase58.slice(-4)}`;
  }

  const tokenCfg = DATTO_CONFIG.SOLANA_MINTS[activeToken];
  const priceStr = Number(activeDataset.price_usd).toFixed(2);
  const solanaPayUri =
    `solana:${DATTO_CONFIG.SOLANA_MERCHANT_WALLET}` +
    `?amount=${priceStr}` +
    `&spl-token=${tokenCfg.mint}` +
    `&reference=${ephemeralReferenceBase58}` +
    `&label=${encodeURIComponent('Datto Data Warehouse')}` +
    `&message=${encodeURIComponent(activeDataset.slug)}`;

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
    document.getElementById('sol-connect-pay-label').textContent = `Connect Wallet & Pay ${amt} ${tokenSymbol}`;
    document.getElementById('sol-instruction-line').innerHTML =
      `Scan with Phantom/Solflare Mobile to send <span class="font-mono-tech text-cyan-300 font-semibold">${amt} ${tokenSymbol}</span>. Download starts automatically once confirmed.`;
    document.getElementById('sol-amount-fee-line').textContent = `Amount: ${amt} ${tokenSymbol} (SPL) • Fee: ~$0.001 SOL`;
  }

  renderSolanaQr();
}

function showResultMessage(html, variant = 'success') {
  resultBanner.classList.remove('hidden');
  const styles = {
    success: 'rounded-xl p-4 border border-emerald-400/40 bg-emerald-500/10 text-emerald-100 text-xs sm:text-sm',
    info: 'rounded-xl p-4 border border-cyan-400/45 bg-cyan-500/10 text-cyan-100 text-xs sm:text-sm',
    error: 'rounded-xl p-4 border border-rose-400/40 bg-rose-500/10 text-rose-100 text-xs sm:text-sm',
  };
  resultBanner.className = styles[variant] || styles.info;
  resultBanner.innerHTML = html;
}

async function triggerVerifiedDownload(payload, buttonEl = null, labelEl = null, defaultText = '') {
  if (buttonEl) {
    buttonEl.disabled = true;
    buttonEl.classList.add('opacity-75');
  }
  if (labelEl) labelEl.textContent = 'Verifying & Streaming Parquet...';

  try {
    const response = await fetch('/api/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const contentType = response.headers.get('content-type') || '';

    if ([404, 405, 501].includes(response.status) || contentType.includes('text/html')) {
      showResultMessage(
        `<strong>Local Preview Mode:</strong> Verification payload validated client-side (<code class="font-mono-tech">${escapeHtml(payload.payment_method)}</code> for <code class="font-mono-tech">${escapeHtml(payload.dataset_slug)}</code>). Deploy to Cloudflare Pages with R2 &amp; KV bindings to stream <code class="font-mono-tech">${escapeHtml(payload.dataset_slug)}.parquet</code>.`,
        'success'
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

    if (payload.payment_method === 'gumroad' && payload.license_key) {
      try {
        sessionStorage.setItem('datto_license_key', payload.license_key);
        sessionStorage.setItem('datto_license_slug', payload.dataset_slug);
      } catch {
        /* storage unavailable — vault stays locked */
      }
      renderAllAccessVault(payload.license_key);
    }

    showResultMessage(
      `<strong>Verified!</strong> Download started automatically for <code class="font-mono-tech">${escapeHtml(payload.dataset_slug)}.parquet</code>.`,
      'success'
    );
    showToast('Payment verified! Streaming dataset from Cloudflare R2.', 'success');
  } catch (err) {
    showResultMessage(escapeHtml(err.message), 'error');
    showToast(err.message, 'error');
  } finally {
    if (buttonEl) {
      buttonEl.disabled = false;
      buttonEl.classList.remove('opacity-75');
    }
    if (labelEl && defaultText) labelEl.textContent = defaultText;
  }
}

function stopReferencePolling() {
  if (referencePollTimer) {
    clearInterval(referencePollTimer);
    referencePollTimer = null;
  }
}

function startReferencePolling() {
  stopReferencePolling();
  if (referenceMatched || activeTab !== 'solana' || !ephemeralReferenceBase58 || !activeDataset) return;

  const statusEl = document.getElementById('sol-ref-poll-status');
  const pollOnce = async () => {
    if (referenceMatched || activeTab !== 'solana' || document.hidden) return;
    try {
      const res = await fetch(`/api/check-solana-ref?ref=${encodeURIComponent(ephemeralReferenceBase58)}`, {
        cache: 'no-store',
      });
      if ([404, 405, 501].includes(res.status)) {
        if (statusEl) statusEl.textContent = 'QR ready (polling active on CF Pages)';
        stopReferencePolling();
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (data.found && data.signature) {
        referenceMatched = true;
        stopReferencePolling();
        if (statusEl) statusEl.textContent = 'Confirmed on-chain!';
        showResultMessage(
          `<strong>Solana Pay Confirmed!</strong> On-chain TX <code class="font-mono-tech">${escapeHtml(data.signature.slice(0, 14))}...</code> detected. Downloading Parquet...`,
          'info'
        );
        await triggerVerifiedDownload({
          payment_method: 'solana_spl',
          tx_signature: data.signature,
          dataset_slug: activeDataset.slug,
        });
      }
    } catch {
      // Transient RPC error; keep polling silently
    }
  };

  referencePollTimer = setInterval(pollOnce, 3000);
}

async function handleOneClickSolanaWalletPay() {
  const btn = document.getElementById('sol-connect-pay-btn');
  const spinner = document.getElementById('sol-connect-spinner');
  const label = document.getElementById('sol-connect-pay-label');
  const defaultLabel = `Connect Wallet & Pay ${Number(activeDataset.price_usd).toFixed(2)} ${activeToken}`;

  const provider = getInjectedSolanaProvider();
  if (!provider) {
    showToast('No Solana browser wallet detected (Phantom/Solflare/Backpack). Scan the QR code instead.', 'error');
    return;
  }
  if (!window.solanaWeb3) {
    showToast('Solana Web3 SDK is still loading — please wait a moment and retry.', 'error');
    return;
  }

  const web3 = window.solanaWeb3;
  btn.disabled = true;
  spinner.classList.remove('hidden');
  label.textContent = 'Connecting Wallet...';

  try {
    const connResp = await provider.connect();
    const buyerPubkey = connResp?.publicKey
      ? new web3.PublicKey(connResp.publicKey.toString())
      : new web3.PublicKey(provider.publicKey.toString());

    const rpcUrl = DATTO_CONFIG.SOLANA_RPC_URL || 'https://api.mainnet-beta.solana.com';
    const connection = new web3.Connection(rpcUrl, 'confirmed');

    const tokenCfg = DATTO_CONFIG.SOLANA_MINTS[activeToken];
    const mintPubkey = new web3.PublicKey(tokenCfg.mint);
    const merchantPubkey = new web3.PublicKey(DATTO_CONFIG.SOLANA_MERCHANT_WALLET);
    const tokenProgramId = new web3.PublicKey(TOKEN_PROGRAM_ID_STR);
    const assocProgramId = new web3.PublicKey(ASSOCIATED_TOKEN_PROGRAM_ID_STR);
    const systemProgramId = new web3.PublicKey(SYSTEM_PROGRAM_ID_STR);

    const buyerAta = deriveAssociatedTokenAddress(web3, buyerPubkey, mintPubkey);
    const merchantAta = deriveAssociatedTokenAddress(web3, merchantPubkey, mintPubkey);

    const tx = new web3.Transaction();

    // Ensure merchant ATA exists on-chain using CreateAssociatedTokenAccountIdempotent (index 1)
    const merchantAtaInfo = await connection.getAccountInfo(merchantAta);
    if (!merchantAtaInfo) {
      tx.add(
        new web3.TransactionInstruction({
          programId: assocProgramId,
          keys: [
            { pubkey: buyerPubkey, isSigner: true, isWritable: true },
            { pubkey: merchantAta, isSigner: false, isWritable: true },
            { pubkey: merchantPubkey, isSigner: false, isWritable: false },
            { pubkey: mintPubkey, isSigner: false, isWritable: false },
            { pubkey: systemProgramId, isSigner: false, isWritable: false },
            { pubkey: tokenProgramId, isSigner: false, isWritable: false },
          ],
          data: new Uint8Array([1]),
        })
      );
    }

    // SPL Token transferChecked (instruction index 12)
    const baseUnits = BigInt(Math.round(Number(activeDataset.price_usd) * Math.pow(10, tokenCfg.decimals)));
    const transferData = new Uint8Array(10);
    transferData[0] = 12;
    transferData.set(uint64ToLeBytes(baseUnits), 1);
    transferData[9] = tokenCfg.decimals;

    const keys = [
      { pubkey: buyerAta, isSigner: false, isWritable: true },
      { pubkey: mintPubkey, isSigner: false, isWritable: false },
      { pubkey: merchantAta, isSigner: false, isWritable: true },
      { pubkey: buyerPubkey, isSigner: true, isWritable: false },
    ];
    if (ephemeralReferenceBase58) {
      keys.push({ pubkey: new web3.PublicKey(ephemeralReferenceBase58), isSigner: false, isWritable: false });
    }

    tx.add(
      new web3.TransactionInstruction({
        programId: tokenProgramId,
        keys,
        data: transferData,
      })
    );

    const { blockhash, lastValidBlockHeight } = await connection.getLatestBlockhash('confirmed');
    tx.recentBlockhash = blockhash;
    tx.feePayer = buyerPubkey;

    label.textContent = 'Approve Payment in Wallet...';
    let signature = '';
    if (typeof provider.signAndSendTransaction === 'function') {
      const sent = await provider.signAndSendTransaction(tx);
      signature = sent.signature || sent;
    } else {
      const signed = await provider.signTransaction(tx);
      signature = await connection.sendRawTransaction(signed.serialize());
    }

    label.textContent = 'Confirming On-Chain...';
    showResultMessage(
      `<strong>Transaction Sent!</strong> Confirming <code class="font-mono-tech">${escapeHtml(signature.slice(0, 14))}...</code> on Solana Mainnet...`,
      'info'
    );

    await connection.confirmTransaction({ signature, blockhash, lastValidBlockHeight }, 'confirmed');
    referenceMatched = true;
    stopReferencePolling();

    await triggerVerifiedDownload(
      {
        payment_method: 'solana_spl',
        tx_signature: signature,
        dataset_slug: activeDataset.slug,
      },
      btn,
      label,
      defaultLabel
    );
  } catch (err) {
    showResultMessage(escapeHtml(err.message || 'Wallet payment cancelled or failed.'), 'error');
    showToast(err.message || 'Wallet payment cancelled.', 'error');
  } finally {
    btn.disabled = false;
    spinner.classList.add('hidden');
    label.textContent = defaultLabel;
  }
}

async function initCheckout() {
  const slug = getQueryParam('slug', 'web-ui-grounding-core');
  const gumroadKeyParam = getQueryParam('gumroad_key', '') || getQueryParam('license_key', '');
  const autoDownloadFlag = getQueryParam('auto_download', '');

  try {
    const { item, isBundle } = await getDatasetBySlug(slug);
    activeDataset = item;

    const amtFormatted = Number(item.price_usd).toFixed(2);
    const sizeText = isBundle
      ? item.size_label
      : `ML-Ready Parquet • ${item.size_short || item.metrics?.size_label || '29.2 MB'}`;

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
    document.getElementById('shortcut-solana-sub').textContent =
      `⚡ Connect Phantom / Solflare or scan QR for ${item.price_usd} USDT/USDC — automatic download on confirmation`;

    const gumroadBtn = document.getElementById('gumroad-open-btn');
    const productCheckoutUrl =
      item.gumroad_url ||
      DATTO_CONFIG.GUMROAD.productUrls[item.slug] ||
      DATTO_CONFIG.GUMROAD.allAccessUrl;
    if (gumroadBtn) gumroadBtn.href = productCheckoutUrl;

    document.getElementById('sol-wallet-address').textContent = DATTO_CONFIG.SOLANA_MERCHANT_WALLET;

    const supportEl = document.getElementById('checkout-support-email');
    if (supportEl) {
      supportEl.textContent = DATTO_CONFIG.SUPPORT_EMAIL;
      supportEl.href = `mailto:${DATTO_CONFIG.SUPPORT_EMAIL}`;
    }

    const licenseInput = document.getElementById('gumroad-license-input');
    if (gumroadKeyParam && licenseInput) {
      licenseInput.value = gumroadKeyParam;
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

    // 1-Click Solana Wallet Adapter Pay
    document.getElementById('sol-connect-pay-btn').addEventListener('click', handleOneClickSolanaWalletPay);

    // Manual Gumroad fallback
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

    // Paste key from clipboard (Gumroad receipt)
    const pasteKeyBtn = document.getElementById('gumroad-paste-btn');
    if (pasteKeyBtn) {
      pasteKeyBtn.addEventListener('click', async () => {
        const statusEl = document.getElementById('gumroad-key-status');
        try {
          const clip = await navigator.clipboard.readText();
          const text = (clip || '').trim();
          if (!text) {
            showToast('Clipboard is empty — copy the key from your Gumroad receipt first.', 'error');
            return;
          }
          licenseInput.value = text;
          if (statusEl) {
            statusEl.classList.remove('hidden');
            statusEl.textContent = `Key pasted (${text.length} characters). Press “Verify & Download Parquet”.`;
          }
          showToast('License key pasted from clipboard.', 'success');
        } catch {
          showToast('Clipboard permission denied — paste manually with Ctrl/Cmd+V.', 'error');
          licenseInput.focus();
        }
      });
    }

    // All-Access vault (12 individual packs)
    if (isBundle) {
      let savedKey = '';
      try {
        savedKey = sessionStorage.getItem('datto_license_key') || '';
      } catch {
        savedKey = '';
      }
      renderAllAccessVault(savedKey);
    }

    // Manual Solana TX fallback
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
        'Verify TX Signature & Download Parquet →'
      );
      solSpinner.classList.add('hidden');
    });

    window.addEventListener('load', () => {
      if (activeTab === 'solana') renderSolanaQr();
    });

    // Auto-trigger Gumroad download immediately if redirected back with ?gumroad_key=...&auto_download=1
    if (gumroadKeyParam && (autoDownloadFlag === '1' || getQueryParam('gumroad_key', '') !== '')) {
      showResultMessage(
        '<strong>Payment confirmed via Gumroad!</strong> Verifying license &amp; starting your Parquet download...',
        'info'
      );
      await triggerVerifiedDownload({
        payment_method: 'gumroad',
        license_key: gumroadKeyParam,
        dataset_slug: item.slug,
      });
    }
  } catch (err) {
    showToast(err.message, 'error');
  }
}

/* ------------------------------------------------------------------ *
 * All-Access Warehouse Vault: one-click download for every live pack *
 * ------------------------------------------------------------------ */
async function renderAllAccessVault(licenseKey = '') {
  const vault = document.getElementById('all-access-vault');
  if (!vault) return;

  let key = licenseKey;
  if (!key) {
    try {
      key = sessionStorage.getItem('datto_license_key') || '';
    } catch {
      key = '';
    }
  }

  let datasets = [];
  try {
    const res = await fetch('data/datasets.json', { cache: 'no-store' });
    const data = await res.json();
    datasets = data.datasets || [];
  } catch {
    vault.classList.remove('hidden');
    vault.innerHTML = '<p class="text-xs text-rose-300">Could not load the dataset index.</p>';
    return;
  }

  vault.classList.remove('hidden');
  const unlocked = Boolean(key);

  vault.innerHTML = `
    <div class="flex items-center justify-between gap-3 mb-3">
      <h3 class="text-sm font-bold text-white">All-Access Warehouse Vault</h3>
      <span class="text-[11px] ${unlocked ? 'text-emerald-300' : 'text-amber-300'}">
        ${unlocked ? 'Unlocked — download every pack below' : 'Verify your All-Access key above to unlock'}
      </span>
    </div>
    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
      ${datasets
        .map(
          (d) => `
        <button type="button"
          class="vault-download-btn flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg border border-white/10 bg-white/[0.03] hover:border-cyan-400/50 text-left cursor-pointer ${unlocked ? '' : 'opacity-50'}"
          data-slug="${escapeHtml(d.slug)}" ${unlocked ? '' : 'disabled'}>
          <span class="text-[12px] text-slate-200">${escapeHtml(d.title)}</span>
          <span class="text-[10px] font-mono-tech text-cyan-300">${Number(d.rows_count || 0).toLocaleString('en-US')} rows ↓</span>
        </button>`
        )
        .join('')}
    </div>
    <p class="text-[10px] text-slate-500 mt-2">Each click verifies your key again and streams that pack's Parquet from R2. Files stay in your browser downloads.</p>
  `;

  vault.querySelectorAll('.vault-download-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      if (!key) {
        showToast('Verify an All-Access key first.', 'error');
        return;
      }
      const slug = btn.dataset.slug;
      const label = btn.querySelector('span:last-child');
      const original = label ? label.textContent : '';
      if (label) label.textContent = 'Streaming…';
      await triggerVerifiedDownload({ payment_method: 'gumroad', license_key: key, dataset_slug: slug }, btn, label, original);
      if (label) label.textContent = original;
    });
  });
}

initCheckout();
