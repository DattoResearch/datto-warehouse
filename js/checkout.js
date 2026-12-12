/**
 * Instant checkout — three payment rails, all verified server-side.
 *   1. PayPal Orders v2 (card + PayPal balance)
 *   2. Stripe Checkout Session (card / Apple Pay / Google Pay)
 *   3. Solana SPL transferChecked (USDC/USDT) + Solana Pay QR
 * No price is ever read from the client for charging: the server recalculates from its catalog.
 */
import { initSharedChrome, getDatasetBySlug, getQueryParam, showToast, escapeHtml } from './data-loader.js';

initSharedChrome('catalog');

const TOKEN_PROGRAM_ID_STR = 'TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA';
const ASSOCIATED_TOKEN_PROGRAM_ID_STR = 'ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL';
const SYSTEM_PROGRAM_ID_STR = '11111111111111111111111111111111';

const state = {
  dataset: null,
  config: null,
  tab: 'paypal',
  token: 'USDC',
  reference: '',
  pollTimer: null,
  grantId: null,
  method: null,
  paypalOrderId: null,
  polling: false,
};

const $ = (id) => document.getElementById(id);

/* ---------- helpers ---------- */
async function api(path, body, method = 'POST') {
  const res = await fetch(path, {
    method,
    headers: method === 'POST' ? { 'Content-Type': 'application/json' } : undefined,
    body: method === 'POST' ? JSON.stringify(body || {}) : undefined,
  });
  let json = {};
  try {
    json = await res.json();
  } catch {
    json = {};
  }
  return { ok: res.ok, status: res.status, json };
}

function banner(html, variant = 'info') {
  const el = $('checkout-result-banner');
  const palette = {
    info: 'border-cyan-400/40 bg-cyan-400/[0.08] text-cyan-100',
    success: 'border-emerald-400/40 bg-emerald-400/[0.08] text-emerald-100',
    error: 'border-rose-400/40 bg-rose-400/[0.08] text-rose-100',
  };
  el.className = `rounded-xl p-4 border text-xs sm:text-sm ${palette[variant] || palette.info}`;
  el.innerHTML = html;
  el.classList.remove('hidden');
}

function railAvailable(name) {
  if (name === 'stripe') return Boolean(state.config?.stripe_enabled);
  if (name === 'paypal') return Boolean(state.config?.paypal_enabled);
  return true;
}

function setTab(tab) {
  if (!railAvailable(tab)) tab = 'solana';
  state.tab = tab;
  for (const name of ['paypal', 'stripe', 'solana']) {
    const btn = $(`tab-btn-${name}`);
    const panel = $(`panel-${name}`);
    const active = name === tab;
    if (!btn || !panel) continue;
    btn.classList.toggle('is-active', active);
    btn.setAttribute('aria-selected', String(active));
    panel.classList.toggle('hidden', !active);
  }
  if (tab === 'solana') startPolling();
  else stopPolling();
}

/** Hide rails that this deployment cannot serve (Stripe is not available to Indonesian merchants). */
function applyRailAvailability() {
  const pairs = [
    ['stripe', 'tab-btn-stripe', 'panel-stripe'],
    ['paypal', 'tab-btn-paypal', 'panel-paypal'],
  ];
  for (const [rail, btnId, panelId] of pairs) {
    const hide = !railAvailable(rail);
    const btn = $(btnId);
    const panel = $(panelId);
    if (btn) btn.classList.toggle('hidden', hide);
    if (panel) panel.classList.toggle('hidden', hide || state.tab !== rail);
  }
  const grid = document.querySelector('[role="tablist"]');
  if (grid) grid.className = railAvailable('stripe') ? 'grid grid-cols-1 sm:grid-cols-3 gap-2.5' : 'grid grid-cols-1 sm:grid-cols-2 gap-2.5';
}

function money(usd) {
  return `$${Number(usd).toFixed(2)}`;
}

/* ---------- summary ---------- */
async function renderSummary() {
  const slug = getQueryParam('slug', 'web-ui-grounding-core');
  const { item } = await getDatasetBySlug(slug);
  state.dataset = item;
  $('summary-title').textContent = item.title;
  $('summary-price').textContent = `${money(item.price_usd)} USD · ${Number(item.price_usd).toFixed(2)} USDC/USDT`;
  $('summary-meta').textContent = `${Number(item.rows_count).toLocaleString()} rows · ${Number(item.annotated_count).toLocaleString()} annotations · ${item.size_short || 'Parquet'}`;
  $('summary-size-badge').textContent = item.slug === 'all-access-pass' ? '17 datasets · bundle' : 'ML-Ready Parquet';
  $('stripe-btn-label').textContent = `Pay ${money(item.price_usd)} with Stripe`;
  $('solana-pay-label').textContent = `Connect Wallet & Pay ${Number(item.price_usd).toFixed(2)} ${state.token}`;
  document.title = `Checkout · ${item.title}`;
  return item;
}

/* ---------- PayPal ---------- */
async function initPayPal() {
  const cfg = state.config;
  const statusEl = $('paypal-status');

  if (!cfg.paypal_enabled || !cfg.paypal_client_id) {
    statusEl.textContent = 'PayPal is not configured on this deployment yet — use Stripe or Solana below.';
    statusEl.className = 'text-xs text-amber-300';
    return;
  }

  if (!window.paypal) {
    await new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = `https://www.paypal.com/sdk/js?client-id=${encodeURIComponent(cfg.paypal_client_id)}&currency=USD&intent=capture`;
      s.async = true;
      s.onload = resolve;
      s.onerror = () => reject(new Error('PayPal SDK failed to load'));
      document.head.appendChild(s);
    }).catch((err) => {
      statusEl.textContent = `${err.message}. Use Stripe or Solana.`;
      statusEl.className = 'text-xs text-amber-300';
    });
  }

  if (!window.paypal) return;

  window.paypal
    .Buttons({
      style: { layout: 'vertical', shape: 'rect', label: 'pay', height: 46 },
      createOrder: async () => {
        statusEl.textContent = 'Creating secure order…';
        statusEl.className = 'text-xs text-slate-400';
        const res = await api('/api/paypal/create-order', { slug: state.dataset.slug });
        if (!res.ok || !res.json.order_id) {
          const msg = res.json.message || res.json.error || `HTTP ${res.status}`;
          statusEl.textContent = `Could not start PayPal: ${msg}`;
          statusEl.className = 'text-xs text-rose-300';
          throw new Error(msg);
        }
        state.paypalOrderId = res.json.order_id;
        if (res.json.approve_url) {
          const link = $('paypal-approve-link');
          link.href = res.json.approve_url;
          $('paypal-fallback').classList.remove('hidden');
          $('paypal-confirm-btn').classList.remove('hidden');
          $('paypal-fallback-text').textContent =
            'Pop-up blocked? Open the approval page, then come back and press verify.';
        }
        return res.json.order_id;
      },
      onApprove: async (data) => {
        statusEl.textContent = 'Approving and capturing payment…';
        await capturePayPal(data.orderID || state.paypalOrderId);
      },
      onError: (err) => {
        statusEl.textContent = `PayPal error: ${err?.message || err}`;
        statusEl.className = 'text-xs text-rose-300';
      },
      onCancel: () => {
        statusEl.textContent = 'PayPal checkout cancelled — nothing was charged.';
        statusEl.className = 'text-xs text-slate-400';
      },
    })
    .render('#paypal-buttons');

  $('paypal-confirm-btn').addEventListener('click', async () => {
    if (!state.paypalOrderId) {
      statusEl.textContent = 'No order yet — press a PayPal button first.';
      return;
    }
    await capturePayPal(state.paypalOrderId);
  });
}

async function capturePayPal(orderId) {
  const statusEl = $('paypal-status');
  statusEl.textContent = 'Verifying capture with PayPal…';
  const res = await api('/api/paypal/capture-order', { order_id: orderId, slug: state.dataset.slug });
  if (!res.ok || !res.json.grant_id) {
    statusEl.textContent = `Verification failed: ${res.json.message || res.json.error || res.status}`;
    statusEl.className = 'text-xs text-rose-300';
    return;
  }
  statusEl.textContent = 'Payment captured and verified.';
  statusEl.className = 'text-xs text-emerald-300';
  unlockDownload(res.json.grant_id, 'paypal');
}

/* ---------- Stripe ---------- */
async function initStripe() {
  const btn = $('stripe-btn');
  const statusEl = $('stripe-status');

  if (!state.config.stripe_enabled) {
    statusEl.textContent = 'Stripe is not enabled on this deployment — use PayPal (card) or Solana.';
    statusEl.className = 'text-xs text-amber-300';
    btn.disabled = true;
    btn.classList.add('opacity-50', 'cursor-not-allowed');
    return;
  }

  btn.addEventListener('click', async () => {
    btn.disabled = true;
    statusEl.textContent = 'Creating Stripe session…';
    const res = await api('/api/stripe/create-session', { slug: state.dataset.slug });
    if (!res.ok || !res.json.url) {
      statusEl.textContent = `Stripe error: ${res.json.message || res.json.error || res.status}`;
      statusEl.className = 'text-xs text-rose-300';
      btn.disabled = false;
      return;
    }
    window.location.href = res.json.url;
  });
}

async function handleStripeReturn(sessionId) {
  banner('Verifying your Stripe payment…', 'info');
  const res = await api('/api/stripe/verify-session', { session_id: sessionId, slug: state.dataset.slug });
  if (!res.ok || !res.json.grant_id) {
    banner(`Stripe verification failed: <code>${escapeHtml(res.json.error || String(res.status))}</code>`, 'error');
    return;
  }
  banner('Stripe payment verified.', 'success');
  unlockDownload(res.json.grant_id, 'stripe');
}

/* ---------- Solana ---------- */
function deriveAta(web3, owner, mint) {
  const tokenProgram = new web3.PublicKey(TOKEN_PROGRAM_ID_STR);
  const assocProgram = new web3.PublicKey(ASSOCIATED_TOKEN_PROGRAM_ID_STR);
  const [ata] = web3.PublicKey.findProgramAddressSync(
    [owner.toBytes(), tokenProgram.toBytes(), mint.toBytes()],
    assocProgram
  );
  return ata;
}

function u64le(value) {
  const bytes = new Uint8Array(8);
  let v = BigInt(value);
  for (let i = 0; i < 8; i++) {
    bytes[i] = Number(v & 0xffn);
    v >>= 8n;
  }
  return bytes;
}

function newReference() {
  if (window.solanaWeb3?.Keypair) return window.solanaWeb3.Keypair.generate().publicKey.toBase58();
  const alphabet = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz';
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  let out = '';
  for (let i = 0; i < 44; i++) out += alphabet[bytes[i % 32] % alphabet.length];
  return out;
}

function injectedProvider() {
  if (window.phantom?.solana?.isPhantom) return window.phantom.solana;
  if (window.solflare?.isSolflare) return window.solflare;
  if (window.backpack) return window.backpack;
  if (window.solana?.isPhantom || window.solana?.connect) return window.solana;
  return null;
}

function mintFor(token) {
  return token === 'USDT' ? state.config.solana.usdt_mint : state.config.solana.usdc_mint;
}

function renderQr() {
  const el = $('solana-qr');
  if (!el) return;
  el.innerHTML = '';
  if (!state.reference) return;
  const amount = Number(state.dataset.price_usd).toFixed(2);
  const url =
    `solana:${state.config.solana.recipient}` +
    `?amount=${amount}` +
    `&spl-token=${mintFor(state.token)}` +
    `&reference=${state.reference}` +
    `&label=${encodeURIComponent('Datto Data Warehouse')}` +
    `&message=${encodeURIComponent(state.dataset.title.slice(0, 60))}`;
  $('solana-ref-label').textContent = `ref ${state.reference.slice(0, 8)}…${state.reference.slice(-6)}`;
  if (window.QRCode) new window.QRCode(el, { text: url, width: 132, height: 132, correctLevel: window.QRCode.CorrectLevel.M });
  else el.innerHTML = `<a class="text-[10px] text-slate-900 break-all" href="${escapeHtml(url)}">open in wallet</a>`;
}

function startPolling() {
  stopPolling();
  if (!state.reference || state.grantId) return;
  state.pollTimer = setInterval(async () => {
    if (state.polling || state.grantId) return;
    state.polling = true;
    try {
      const res = await api(
        `/api/check-solana-ref?ref=${encodeURIComponent(state.reference)}&slug=${encodeURIComponent(state.dataset.slug)}`,
        null,
        'GET'
      );
      if (res.json?.verified && res.json.grant_id) {
        stopPolling();
        $('solana-status').textContent = 'Transfer detected on-chain.';
        unlockDownload(res.json.grant_id, 'solana');
      } else if (res.json?.found) {
        $('solana-status').textContent = 'Transaction seen — confirming amount…';
      }
    } catch {
      /* keep polling silently */
    } finally {
      state.polling = false;
    }
  }, 3000);
}

function stopPolling() {
  if (state.pollTimer) clearInterval(state.pollTimer);
  state.pollTimer = null;
}

async function payWithWallet() {
  const provider = injectedProvider();
  const label = $('solana-pay-label');
  const statusEl = $('solana-status');
  if (!provider) {
    statusEl.textContent = 'No Solana wallet found. Install Phantom/Solflare or scan the QR instead.';
    statusEl.className = 'text-xs text-rose-300';
    return;
  }
  if (!window.solanaWeb3) {
    statusEl.textContent = 'Solana library still loading — try again in a second.';
    return;
  }

  const web3 = window.solanaWeb3;
  label.textContent = 'Connecting wallet…';
  try {
    const connected = await provider.connect();
    const buyer = new web3.PublicKey(connected?.publicKey?.toString() || provider.publicKey.toString());
    const connection = new web3.Connection(state.config.solana.rpc_url || 'https://solana-rpc.publicnode.com', 'confirmed');

    const mint = new web3.PublicKey(mintFor(state.token));
    const merchant = new web3.PublicKey(state.config.solana.recipient);
    const tokenProgram = new web3.PublicKey(TOKEN_PROGRAM_ID_STR);
    const assocProgram = new web3.PublicKey(ASSOCIATED_TOKEN_PROGRAM_ID_STR);
    const systemProgram = new web3.PublicKey(SYSTEM_PROGRAM_ID_STR);

    const buyerAta = deriveAta(web3, buyer, mint);
    const merchantAta = deriveAta(web3, merchant, mint);

    const tx = new web3.Transaction();
    if (!(await connection.getAccountInfo(merchantAta))) {
      tx.add(
        new web3.TransactionInstruction({
          programId: assocProgram,
          keys: [
            { pubkey: buyer, isSigner: true, isWritable: true },
            { pubkey: merchantAta, isSigner: false, isWritable: true },
            { pubkey: merchant, isSigner: false, isWritable: false },
            { pubkey: mint, isSigner: false, isWritable: false },
            { pubkey: systemProgram, isSigner: false, isWritable: false },
            { pubkey: tokenProgram, isSigner: false, isWritable: false },
          ],
          data: new Uint8Array([1]),
        })
      );
    }

    const decimals = 6;
    const baseUnits = BigInt(Math.round(Number(state.dataset.price_usd) * 10 ** decimals));
    const data = new Uint8Array(10);
    data[0] = 12;
    data.set(u64le(baseUnits), 1);
    data[9] = decimals;

    const keys = [
      { pubkey: buyerAta, isSigner: false, isWritable: true },
      { pubkey: mint, isSigner: false, isWritable: false },
      { pubkey: merchantAta, isSigner: false, isWritable: true },
      { pubkey: buyer, isSigner: true, isWritable: false },
    ];
    if (state.reference) keys.push({ pubkey: new web3.PublicKey(state.reference), isSigner: false, isWritable: false });
    tx.add(new web3.TransactionInstruction({ programId: tokenProgram, keys, data }));

    const { blockhash, lastValidBlockHeight } = await connection.getLatestBlockhash('confirmed');
    tx.recentBlockhash = blockhash;
    tx.feePayer = buyer;

    label.textContent = 'Approve in wallet…';
    let signature = '';
    if (typeof provider.signAndSendTransaction === 'function') {
      const sent = await provider.signAndSendTransaction(tx);
      signature = sent?.signature || sent;
    } else {
      const signed = await provider.signTransaction(tx);
      signature = await connection.sendRawTransaction(signed.serialize());
    }

    label.textContent = 'Confirming on-chain…';
    statusEl.textContent = `Sent ${String(signature).slice(0, 12)}… waiting for confirmation`;
    await connection.confirmTransaction({ signature, blockhash, lastValidBlockHeight }, 'confirmed');

    statusEl.textContent = 'Confirmed — verifying amount…';
    const res = await api('/api/solana/verify-payment', { signature, slug: state.dataset.slug });
    if (!res.ok || !res.json.grant_id) {
      statusEl.textContent = `Verification failed: ${res.json.error || res.status}`;
      statusEl.className = 'text-xs text-rose-300';
      return;
    }
    unlockDownload(res.json.grant_id, 'solana');
  } catch (err) {
    statusEl.textContent = err?.message || 'Wallet payment cancelled.';
    statusEl.className = 'text-xs text-rose-300';
  } finally {
    label.textContent = `Connect Wallet & Pay ${Number(state.dataset.price_usd).toFixed(2)} ${state.token}`;
  }
}

/* ---------- download ---------- */
function unlockDownload(grantId, method) {
  state.grantId = grantId;
  state.method = method;
  $('download-panel').classList.remove('hidden');
  $('dl-method').textContent =
    method === 'paypal' ? 'PayPal capture verified' : method === 'stripe' ? 'Stripe session paid' : 'Solana transfer verified';
  const cliSnippet = $('dl-cli-snippet');
  if (cliSnippet) {
    const slug = state.dataset?.slug || '<slug>';
    cliSnippet.textContent = slug === 'all-access-pass'
      ? `# all-access grant — pull one pack or the whole vault:\ndatto pull <slug> --grant ${grantId}\ndatto pull --bundle all-access-pass --grant ${grantId}\ndatto verify-hash <slug>.parquet`
      : `# pull + verify with the official CLI:\ndatto pull ${slug} --grant ${grantId}\ndatto verify-hash ${slug}.parquet`;
  }
  $('download-panel').scrollIntoView({ behavior: 'smooth', block: 'center' });

  if (state.dataset.slug === 'all-access-pass') {
    renderVault();
  } else {
    $('dl-primary-btn').textContent = `Download ${state.dataset.title} (Parquet)`;
    $('dl-primary-btn').onclick = () => downloadOne(state.dataset.slug, state.dataset.title);
  }
}

async function downloadOne(slug, title) {
  const statusEl = $('dl-status');
  statusEl.textContent = `Preparing ${title}…`;
  const res = await fetch('/api/download', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dataset_slug: slug, grant_id: state.grantId }),
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      msg = (await res.json()).error || msg;
    } catch {
      /* ignore */
    }
    statusEl.textContent = `Download failed: ${msg}`;
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${slug}.parquet`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  statusEl.textContent = `Downloaded ${slug}.parquet (${(blob.size / 1048576).toFixed(1)} MB)`;
}

async function renderVault() {
  const box = $('dl-allaccess');
  box.classList.remove('hidden');
  $('dl-primary-btn').classList.add('hidden');
  const grid = $('dl-allaccess-grid');
  grid.innerHTML = '<p class="text-xs text-slate-400">Loading 17 datasets…</p>';

  const res = await api('/api/download', { dataset_slug: 'all-access-pass', grant_id: state.grantId });
  if (!res.ok || !Array.isArray(res.json.files)) {
    grid.innerHTML = `<p class="text-xs text-rose-300">Could not load vault: ${escapeHtml(res.json.error || String(res.status))}</p>`;
    return;
  }
  grid.innerHTML = res.json.files
    .map(
      (f) => `<button type="button" data-slug="${escapeHtml(f.slug)}" data-title="${escapeHtml(f.title)}"
        class="text-left px-3 py-2.5 rounded-lg bg-white/[0.04] border border-white/10 hover:border-cyan-400/40 transition-colors cursor-pointer">
        <span class="block text-xs font-semibold text-white">${escapeHtml(f.title)}</span>
        <span class="block text-[11px] text-slate-400 font-mono-tech">${escapeHtml(f.slug)} · $${f.price_usd}</span>
      </button>`
    )
    .join('');
  grid.querySelectorAll('button[data-slug]').forEach((btn) => {
    btn.addEventListener('click', () => downloadOne(btn.dataset.slug, btn.dataset.title));
  });
  $('dl-status').textContent = 'Pick any dataset — your All-Access grant covers all 17.';
}

/* ---------- boot ---------- */
async function boot() {
  try {
    const cfgRes = await api('/api/payment-config', null, 'GET');
    state.config = cfgRes.json;
  } catch {
    state.config = { paypal_enabled: false, stripe_enabled: false, solana: { recipient: '', usdc_mint: '', usdt_mint: '' } };
  }

  await renderSummary();
  applyRailAvailability();
  setTab(railAvailable('paypal') ? 'paypal' : 'solana');

  state.reference = newReference();
  renderQr();

  $('tab-btn-paypal').addEventListener('click', () => setTab('paypal'));
  $('tab-btn-stripe').addEventListener('click', () => setTab('stripe'));
  $('tab-btn-solana').addEventListener('click', () => setTab('solana'));

  $('token-btn-usdc').addEventListener('click', () => {
    state.token = 'USDC';
    $('solana-token-label').textContent = 'USDC';
    $('token-btn-usdc').className = 'px-3 py-1.5 rounded-lg text-xs font-mono-tech border border-cyan-400/50 text-cyan-200 bg-cyan-400/10 cursor-pointer';
    $('token-btn-usdt').className = 'px-3 py-1.5 rounded-lg text-xs font-mono-tech border border-white/15 text-slate-300 cursor-pointer';
    $('solana-pay-label').textContent = `Connect Wallet & Pay ${Number(state.dataset.price_usd).toFixed(2)} USDC`;
    renderQr();
  });
  $('token-btn-usdt').addEventListener('click', () => {
    state.token = 'USDT';
    $('solana-token-label').textContent = 'USDT';
    $('token-btn-usdt').className = 'px-3 py-1.5 rounded-lg text-xs font-mono-tech border border-cyan-400/50 text-cyan-200 bg-cyan-400/10 cursor-pointer';
    $('token-btn-usdc').className = 'px-3 py-1.5 rounded-lg text-xs font-mono-tech border border-white/15 text-slate-300 cursor-pointer';
    $('solana-pay-label').textContent = `Connect Wallet & Pay ${Number(state.dataset.price_usd).toFixed(2)} USDT`;
    renderQr();
  });

  $('solana-pay-btn').addEventListener('click', payWithWallet);

  await initPayPal();
  await initStripe();

  const stripeSession = getQueryParam('stripe_session_id', '');
  if (stripeSession) {
    setTab('stripe');
    await handleStripeReturn(stripeSession);
  }

  const paypalOrder = getQueryParam('paypal_order_id', '') || getQueryParam('token', '');
  if (!stripeSession && paypalOrder && paypalOrder.length > 8) {
    setTab('paypal');
    state.paypalOrderId = paypalOrder;
    await capturePayPal(paypalOrder);
  }

  if (!stripeSession && !paypalOrder) {
    banner('Choose a payment method below — the file unlocks automatically once the money is verified.', 'info');
  }
}

boot().catch((err) => {
  banner(`Checkout could not initialise: ${escapeHtml(err?.message || String(err))}`, 'error');
  if (showToast) showToast('Checkout error', 'error');
});
