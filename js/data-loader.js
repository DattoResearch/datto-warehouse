import { DATTO_CONFIG } from './config.js';

let cachedCatalog = null;

/**
 * Fetch and cache data/datasets.json across page interactions.
 */
export async function loadCatalogData() {
  if (cachedCatalog) return cachedCatalog;
  const response = await fetch('./data/datasets.json', { cache: 'no-cache' });
  if (!response.ok) {
    throw new Error(`Failed to load dataset catalog (${response.status})`);
  }
  cachedCatalog = await response.json();
  return cachedCatalog;
}

let cachedTelemetry = null;

/**
 * Fetch generated warehouse telemetry (data/telemetry_live.json).
 * Best-effort: returns null when unavailable so pages fall back to catalog math.
 */
export async function loadTelemetry() {
  if (cachedTelemetry) return cachedTelemetry;
  try {
    const response = await fetch('./data/telemetry_live.json', { cache: 'no-cache' });
    if (!response.ok) return null;
    cachedTelemetry = await response.json();
    return cachedTelemetry;
  } catch {
    return null;
  }
}

/**
 * Fetch the buyer erratum log (data/erratum.json). Best-effort, never throws.
 * Entries are public remediation records only — no buyer secrets are served.
 */
export async function loadErratum() {
  try {
    const response = await fetch('./data/erratum.json', { cache: 'no-cache' });
    if (!response.ok) return { entries: [] };
    const data = await response.json();
    return { entries: Array.isArray(data?.entries) ? data.entries : [] };
  } catch {
    return { entries: [] };
  }
}

/**
 * Find a dataset (or all-access-pass) by slug with graceful fallback.
 */
export async function getDatasetBySlug(slug) {
  const data = await loadCatalogData();
  if (slug === 'all-access-pass') {
    return { item: data.all_access_pass, isBundle: true, catalog: data };
  }
  const found = data.datasets.find((d) => d.slug === slug);
  return {
    item: found || data.datasets[0],
    isBundle: false,
    catalog: data,
  };
}

/**
 * Compute truthful live warehouse metrics directly from datasets.json.
 */
export function computeLiveWarehouseStats(data) {
  const list = Array.isArray(data?.datasets) ? data.datasets : [];
  const liveCount = list.length;
  const totalItems = list.reduce((sum, ds) => sum + Number(ds.annotated_count || ds.rows_count || 0), 0);
  const allAccessPrice = Number(data?.all_access_pass?.price_usd || 199);
  return { liveCount, totalItems, allAccessPrice };
}

export function getQueryParam(key, fallback = '') {
  const params = new URLSearchParams(window.location.search);
  return params.get(key) || fallback;
}

export function setQueryParam(key, value) {
  const url = new URL(window.location.href);
  if (value === null || value === undefined || value === '') {
    url.searchParams.delete(key);
  } else {
    url.searchParams.set(key, value);
  }
  window.history.replaceState({}, '', url.toString());
}

/**
 * Escape HTML characters before injecting dynamic strings into templates.
 */
export function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Global floating Toast Notification helper.
 */
export function showToast(message, variant = 'info') {
  let container = document.getElementById('datto-toast-root');
  if (!container) {
    container = document.createElement('div');
    container.id = 'datto-toast-root';
    container.className = 'fixed bottom-5 right-5 z-[100] flex flex-col gap-2.5 max-w-sm w-[calc(100%-2.5rem)] pointer-events-none';
    document.body.appendChild(container);
  }

  const palette = {
    success: 'border-emerald-400/50 bg-[#0b1b19]/95 text-emerald-100',
    error: 'border-rose-400/55 bg-[#1f0e16]/95 text-rose-100',
    info: 'border-violet-400/50 bg-[#10162b]/95 text-slate-100',
  };

  const iconSvg =
    variant === 'success'
      ? '<svg class="w-4 h-4 text-emerald-400 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/></svg>'
      : variant === 'error'
      ? '<svg class="w-4 h-4 text-rose-400 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>'
      : '<svg class="w-4 h-4 text-cyan-400 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>';

  const toast = document.createElement('div');
  toast.className = `datto-toast pointer-events-auto flex items-start gap-3 px-4 py-3 rounded-xl border backdrop-blur-xl shadow-2xl text-xs sm:text-sm opacity-0 translate-y-2 ${palette[variant] || palette.info}`;
  toast.innerHTML = `${iconSvg}<span class="leading-relaxed">${escapeHtml(message)}</span>`;
  container.appendChild(toast);

  requestAnimationFrame(() => {
    toast.classList.remove('opacity-0', 'translate-y-2');
  });

  setTimeout(() => {
    toast.classList.add('opacity-0', 'translate-y-2');
    setTimeout(() => toast.remove(), 260);
  }, 4200);
}

/**
 * Render mini crisp SVG/HTML thumbnails for Featured Dataset cards on Landing.
 */
export function renderDatasetThumbnail(type) {
  if (type === 'dashboard-ui') {
    if (type === 'mcp-schema') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-cyan-400/30 bg-[#090e1d] p-2 flex flex-col justify-between shrink-0 font-mono-tech">
        <div class="text-[8px] text-cyan-300 leading-none">{ "mcp": "v1" }</div>
        <div class="space-y-1">
          <div class="w-16 h-1.5 rounded bg-violet-400/50"></div>
          <div class="w-12 h-1.5 rounded bg-emerald-400/50"></div>
        </div>
        <div class="text-[7px] text-slate-400 leading-none">Draft-07 ✓</div>
      </div>`;
  }
  if (type === 'quant-chart') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-sky-400/30 bg-[#081022] p-1.5 flex items-center justify-center shrink-0">
        <svg viewBox="0 0 80 48" class="w-full h-full">
          <polyline fill="none" stroke="#22d3ee" stroke-width="2" points="4,40 16,32 28,35 40,20 52,24 64,11 76,15"/>
          <polyline fill="none" stroke="#a78bfa" stroke-width="1.4" stroke-dasharray="3 2" points="4,44 24,38 48,30 76,22"/>
        </svg>
      </div>`;
  }
  return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-white/15 bg-[#0b1020] p-1.5 flex flex-col gap-1 shrink-0 shadow-inner">
        <div class="flex items-center justify-between">
          <div class="flex gap-0.5"><span class="w-1.5 h-1.5 rounded-full bg-rose-400/80"></span><span class="w-1.5 h-1.5 rounded-full bg-amber-400/80"></span><span class="w-1.5 h-1.5 rounded-full bg-emerald-400/80"></span></div>
          <span class="w-8 h-1.5 rounded bg-cyan-400/50"></span>
        </div>
        <div class="grid grid-cols-3 gap-1 flex-1">
          <div class="rounded bg-violet-500/25 border border-violet-400/50"></div>
          <div class="col-span-2 rounded bg-slate-800/90 border border-cyan-400/40 p-1 flex flex-col justify-between">
            <div class="w-full h-1.5 rounded bg-slate-600/70"></div>
            <div class="w-2/3 h-2 rounded bg-gradient-to-r from-violet-500 to-cyan-400"></div>
          </div>
        </div>
      </div>`;
  }
  if (type === 'saas-form') {
    if (type === 'mcp-schema') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-cyan-400/30 bg-[#090e1d] p-2 flex flex-col justify-between shrink-0 font-mono-tech">
        <div class="text-[8px] text-cyan-300 leading-none">{ "mcp": "v1" }</div>
        <div class="space-y-1">
          <div class="w-16 h-1.5 rounded bg-violet-400/50"></div>
          <div class="w-12 h-1.5 rounded bg-emerald-400/50"></div>
        </div>
        <div class="text-[7px] text-slate-400 leading-none">Draft-07 ✓</div>
      </div>`;
  }
  if (type === 'quant-chart') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-sky-400/30 bg-[#081022] p-1.5 flex items-center justify-center shrink-0">
        <svg viewBox="0 0 80 48" class="w-full h-full">
          <polyline fill="none" stroke="#22d3ee" stroke-width="2" points="4,40 16,32 28,35 40,20 52,24 64,11 76,15"/>
          <polyline fill="none" stroke="#a78bfa" stroke-width="1.4" stroke-dasharray="3 2" points="4,44 24,38 48,30 76,22"/>
        </svg>
      </div>`;
  }
  return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-white/15 bg-slate-100 p-2 flex flex-col justify-between shrink-0 shadow-inner">
        <div class="flex items-center gap-1">
          <span class="w-2 h-2 rounded-full bg-violet-600"></span>
          <span class="w-10 h-1.5 rounded bg-slate-400"></span>
        </div>
        <div class="space-y-1">
          <div class="w-full h-2 rounded border border-slate-300 bg-white"></div>
          <div class="w-4/5 h-2 rounded border border-violet-400 bg-violet-50"></div>
        </div>
        <div class="self-end w-8 h-2 rounded bg-violet-600"></div>
      </div>`;
  }
  if (type === 'botanical') {
    if (type === 'mcp-schema') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-cyan-400/30 bg-[#090e1d] p-2 flex flex-col justify-between shrink-0 font-mono-tech">
        <div class="text-[8px] text-cyan-300 leading-none">{ "mcp": "v1" }</div>
        <div class="space-y-1">
          <div class="w-16 h-1.5 rounded bg-violet-400/50"></div>
          <div class="w-12 h-1.5 rounded bg-emerald-400/50"></div>
        </div>
        <div class="text-[7px] text-slate-400 leading-none">Draft-07 ✓</div>
      </div>`;
  }
  if (type === 'quant-chart') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-sky-400/30 bg-[#081022] p-1.5 flex items-center justify-center shrink-0">
        <svg viewBox="0 0 80 48" class="w-full h-full">
          <polyline fill="none" stroke="#22d3ee" stroke-width="2" points="4,40 16,32 28,35 40,20 52,24 64,11 76,15"/>
          <polyline fill="none" stroke="#a78bfa" stroke-width="1.4" stroke-dasharray="3 2" points="4,44 24,38 48,30 76,22"/>
        </svg>
      </div>`;
  }
  return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-emerald-400/30 bg-gradient-to-br from-[#0e2e1d] via-[#134e2a] to-[#081c12] relative flex items-center justify-center shrink-0">
        <svg viewBox="0 0 80 56" class="w-full h-full">
          <path d="M16 44 C22 18, 46 10, 66 14 C62 36, 40 48, 16 44 Z" fill="#22c55e" fill-opacity="0.38" stroke="#4ade80" stroke-width="1.4"/>
          <path d="M18 43 Q42 28 62 16" stroke="#86efac" stroke-width="1" fill="none"/>
          <rect x="30" y="18" width="20" height="16" rx="2" fill="none" stroke="#22d3ee" stroke-width="1.2" stroke-dasharray="3 2"/>
        </svg>
      </div>`;
  }
  if (type === 'mcp-schema') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-cyan-400/30 bg-[#090e1d] p-2 flex flex-col justify-between shrink-0 font-mono-tech">
        <div class="text-[8px] text-cyan-300 leading-none">{ "mcp": "v1" }</div>
        <div class="space-y-1">
          <div class="w-16 h-1.5 rounded bg-violet-400/50"></div>
          <div class="w-12 h-1.5 rounded bg-emerald-400/50"></div>
        </div>
        <div class="text-[7px] text-slate-400 leading-none">Draft-07 ✓</div>
      </div>`;
  }
  if (type === 'quant-chart') {
    return `
      <div class="w-24 h-16 rounded-lg overflow-hidden border border-sky-400/30 bg-[#081022] p-1.5 flex items-center justify-center shrink-0">
        <svg viewBox="0 0 80 48" class="w-full h-full">
          <polyline fill="none" stroke="#22d3ee" stroke-width="2" points="4,40 16,32 28,35 40,20 52,24 64,11 76,15"/>
          <polyline fill="none" stroke="#a78bfa" stroke-width="1.4" stroke-dasharray="3 2" points="4,44 24,38 48,30 76,22"/>
        </svg>
      </div>`;
  }
  return `
    <div class="w-24 h-16 rounded-lg overflow-hidden border border-white/15 bg-[#0f172a] p-1.5 flex items-center justify-center shrink-0">
      <div class="w-full h-full rounded bg-slate-800/95 border border-cyan-400/40 p-1.5 flex flex-col justify-between">
        <div class="flex justify-between items-center">
          <span class="w-9 h-1.5 rounded bg-slate-400"></span>
          <span class="text-[7px] font-mono text-slate-400">×</span>
        </div>
        <div class="flex gap-1">
          <span class="flex-1 h-2.5 rounded bg-slate-700 border border-slate-500"></span>
          <span class="flex-1 h-2.5 rounded bg-violet-500"></span>
        </div>
      </div>
    </div>`;
}

/**
 * Inject Shared Sticky Navbar, Footer, and Interactive Docs/Legal Modals.
 */
export function initSharedChrome(activePage = 'home') {
  const navTarget = document.getElementById('shared-navbar');
  const footerTarget = document.getElementById('shared-footer');

  const navLinkClass = (key) =>
    `nav-link-item text-sm py-1 ${activePage === key ? 'active' : ''}`;

  if (navTarget) {
    navTarget.innerHTML = `
      <header class="sticky top-0 z-50 border-b border-white/[0.07] bg-[#060812]/80 backdrop-blur-xl">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <a href="index.html" class="flex items-center gap-2.5 group shrink-0">
            <span class="w-8 h-8 rounded-lg bg-violet-500/15 border border-violet-400/35 flex items-center justify-center shadow-[0_0_18px_rgba(139,92,246,0.35)] group-hover:scale-105 transition-transform">
              <svg class="w-4 h-4 text-violet-300" viewBox="0 0 24 24" fill="currentColor">
                <path d="M12 1L14.8 9.2L23 12L14.8 14.8L12 23L9.2 14.8L1 12L9.2 9.2L12 1Z"/>
              </svg>
            </span>
            <span class="text-lg font-extrabold tracking-tight text-white">Datto</span>
          </a>

          <nav class="hidden md:flex items-center gap-8" aria-label="Primary Navigation">
            <a href="index.html" class="${navLinkClass('home')}">Home</a>
            <a href="catalog.html" class="${navLinkClass('catalog')}">Catalog</a>
            <a href="roadmap.html" class="${navLinkClass('roadmap')}">Roadmap</a>
            <a href="docs.html" class="nav-link-item text-sm py-1">Docs</a>
          </nav>

          <div class="flex items-center gap-3">
            <a href="catalog.html" class="hidden sm:inline-flex items-center justify-center px-4 py-2 rounded-lg text-xs sm:text-sm btn-primary-gradient">
              Explore Datasets
            </a>
            <button id="mobile-menu-toggle" type="button" aria-label="Toggle Menu" class="md:hidden inline-flex items-center justify-center w-9 h-9 rounded-lg border border-white/10 bg-white/5 text-slate-200 hover:border-violet-400/50">
              <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/>
              </svg>
            </button>
          </div>
        </div>

        <!-- Mobile Drawer -->
        <div id="mobile-menu-drawer" class="hidden md:hidden border-t border-white/[0.07] bg-[#080b18]/95 backdrop-blur-xl px-4 py-4 space-y-2">
          <a href="index.html" class="block px-3 py-2 rounded-lg text-sm ${activePage === 'home' ? 'bg-violet-500/20 text-white font-semibold' : 'text-slate-300 hover:bg-white/5'}">Home</a>
          <a href="catalog.html" class="block px-3 py-2 rounded-lg text-sm ${activePage === 'catalog' ? 'bg-violet-500/20 text-white font-semibold' : 'text-slate-300 hover:bg-white/5'}">Catalog</a>
          <a href="roadmap.html" class="block px-3 py-2 rounded-lg text-sm ${activePage === 'roadmap' ? 'bg-violet-500/20 text-white font-semibold' : 'text-slate-300 hover:bg-white/5'}">Roadmap</a>
          <a href="docs.html" class="block px-3 py-2 rounded-lg text-sm text-slate-300 hover:bg-white/5">Docs &amp; API Reference</a>
          <a href="catalog.html" class="mt-2 block text-center px-4 py-2.5 rounded-lg text-sm btn-primary-gradient">Explore Datasets</a>
        </div>
      </header>
    `;

    const toggleBtn = document.getElementById('mobile-menu-toggle');
    const drawer = document.getElementById('mobile-menu-drawer');
    if (toggleBtn && drawer) {
      toggleBtn.addEventListener('click', () => drawer.classList.toggle('hidden'));
    }
  }

  if (footerTarget) {
    footerTarget.innerHTML = `
      <footer class="relative z-10 border-t border-white/[0.07] bg-[#050710]/90 mt-20">
        <div class="max-w-6xl mx-auto px-4 sm:px-6 py-8">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-white/[0.06]">
            <a href="index.html" class="text-sm font-bold text-white tracking-tight">Datto Data Warehouse</a>
            <div class="flex flex-wrap items-center gap-5 text-xs text-slate-400">
              <a href="index.html" class="hover:text-white transition-colors">Home</a>
              <a href="catalog.html" class="hover:text-white transition-colors">Catalog</a>
              <a href="index.html#pipeline" class="hover:text-white transition-colors">About</a>
              <a href="roadmap.html" class="hover:text-white transition-colors">Roadmap</a>
              <button type="button" data-open-modal="contact" class="hover:text-white transition-colors cursor-pointer bg-transparent border-0 p-0">Contact</button>
            </div>
          </div>
          <div class="pt-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-[11px] text-slate-500">
            <div class="flex flex-wrap items-center gap-5">
              <a href="terms.html" class="hover:text-slate-300 transition-colors">Terms of Use</a>
              <a href="privacy.html" class="hover:text-slate-300 transition-colors">Privacy Policy</a>
              <a href="legal.html" class="hover:text-slate-300 transition-colors">Legal &amp; Attribution</a>
            </div>
            <p>© 2026 Datto. All rights reserved.</p>
          </div>
        </div>
      </footer>
    `;
  }

  initInfoModalSystem();
  initScrollReveal();
}

function initInfoModalSystem() {
  if (document.getElementById('datto-info-modal')) return;

  const modalEl = document.createElement('div');
  modalEl.id = 'datto-info-modal';
  modalEl.className = 'hidden fixed inset-0 z-[90] datto-modal-backdrop flex items-center justify-center p-4';
  modalEl.innerHTML = `
    <div class="glass-card gradient-border-panel rounded-2xl max-w-2xl w-full max-h-[85vh] flex flex-col overflow-hidden shadow-2xl">
      <div class="px-6 py-4 border-b border-white/10 flex items-center justify-between">
        <div class="flex items-center gap-2.5">
          <span class="w-2.5 h-2.5 rounded-full bg-cyan-400 shadow-[0_0_10px_#22d3ee]"></span>
          <h3 id="datto-modal-title" class="text-base sm:text-lg font-bold text-white"></h3>
        </div>
        <button id="datto-modal-close" type="button" aria-label="Close modal" class="w-8 h-8 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 flex items-center justify-center">
          ✕
        </button>
      </div>
      <div id="datto-modal-body" class="p-6 overflow-y-auto text-sm text-slate-300 space-y-4 leading-relaxed"></div>
    </div>
  `;
  document.body.appendChild(modalEl);

  const modalCopy = {
    docs: {
      title: 'Datto Warehouse — Developer Docs & Delivery Architecture',
      html: `
        <p class="text-slate-200 font-medium">Everything in Datto Data Warehouse ships in standard ML formats (<code class="font-mono-tech text-cyan-300">.parquet</code>, <code class="font-mono-tech text-cyan-300">.coco</code>, <code class="font-mono-tech text-cyan-300">.jsonl</code>) with 0–1000 normalized bounding boxes.</p>
        <div class="rounded-xl bg-[#070b17] border border-white/10 p-4 space-y-2">
          <div class="text-xs font-mono-tech text-violet-300">1. PYTHON / PYARROW QUICKSTART</div>
          <pre class="text-xs font-mono-tech text-slate-200 overflow-x-auto">import pandas as pd
df = pd.read_parquet("web-ui-grounding-core.parquet")
print(df[["sample_id", "viewport", "elements_count"]].head())</pre>
        </div>
        <div class="rounded-xl bg-[#070b17] border border-white/10 p-4 space-y-2">
          <div class="text-xs font-mono-tech text-cyan-300">2. INSTANT SECURE R2 DELIVERY</div>
          <p class="text-xs text-slate-400">After paying via PayPal (card), Stripe, or Solana SPL (USDC / USDT), <code class="font-mono-tech text-slate-200">POST /api/download</code> validates your License Key or on-chain TX signature against Cloudflare KV anti-replay records and streams the dataset directly from private Cloudflare R2 storage.</p>
        </div>
        <div class="flex flex-wrap gap-3 pt-1">
          <a href="catalog.html" class="px-4 py-2 rounded-lg text-xs btn-primary-gradient">Browse Catalog</a>
          <a href="${DATTO_CONFIG.HUGGINGFACE_ORG_URL}" target="_blank" rel="noopener" class="px-4 py-2 rounded-lg text-xs btn-secondary-glass">Hugging Face Free Samples ↗</a>
        </div>
      `,
    },
    terms: {
      title: 'Terms of Use & Commercial License',
      html: `
        <p>Every paid dataset download includes <code class="font-mono-tech text-cyan-300">LICENSE_AUDIT.csv</code> documenting origin permissions and commercial training rights (CC0-1.0, CC-BY-4.0, or MIT/Apache-2.0 for code/MCP schemas).</p>
        <ul class="list-disc pl-5 space-y-1.5 text-slate-400 text-xs sm:text-sm">
          <li>Single-dataset passes authorize commercial model training, fine-tuning, and internal evaluation across your organization.</li>
          <li>All-Access Warehouse Passes ($199) unlock all live Datto datasets and upcoming releases.</li>
          <li>Raw redistribution or reselling of un-transformed Datto Parquet bundles as a competing dataset catalog is prohibited.</li>
        </ul>
      `,
    },
    privacy: {
      title: 'Privacy Policy & Zero-PII Guarantee',
      html: `
        <p>Datto collects zero tracking cookies and stores zero raw payment card data on our servers.</p>
        <ul class="list-disc pl-5 space-y-1.5 text-slate-400 text-xs sm:text-sm">
          <li>Card and PayPal payments are processed by PayPal and Stripe; no raw card details touch Datto servers.</li>
          <li>Solana SPL verification inspects only the public transaction signature against our merchant wallet in Cloudflare KV to prevent replay attacks.</li>
          <li>Custom dataset requests submitted on the Roadmap page are stored only to contact you regarding dataset curation.</li>
        </ul>
      `,
    },
    legal: {
      title: 'Legal Notice & Compliance',
      html: `
        <p>Datto Data Warehouse operates automated web grounding and vision curation pipelines with strict robots/safety filtering and PII scrubbing.</p>
        <p class="text-xs text-slate-400">For takedown inquiries, enterprise DPA requests, or license verification, email <a href="mailto:${DATTO_CONFIG.SUPPORT_EMAIL}" class="text-cyan-300 underline">${DATTO_CONFIG.SUPPORT_EMAIL}</a>.</p>
      `,
    },
    contact: {
      title: 'Contact Datto Engineering & Support',
      html: `
        <p>Need help with a license key, Solana transaction verification, or enterprise volume licensing?</p>
        <div class="rounded-xl bg-[#070b17] border border-white/10 p-4 space-y-2 text-xs">
          <div><span class="text-slate-400">Direct Support Email:</span> <a href="mailto:${DATTO_CONFIG.SUPPORT_EMAIL}" class="font-mono-tech text-cyan-300 hover:underline">${DATTO_CONFIG.SUPPORT_EMAIL}</a></div>
          <div><span class="text-slate-400">Custom Scraping &amp; Labeling:</span> <a href="roadmap.html#custom-request" class="text-violet-300 hover:underline">Submit via Roadmap Request Form →</a></div>
          <div><span class="text-slate-400">Free Evaluation Samples:</span> <a href="${DATTO_CONFIG.HUGGINGFACE_ORG_URL}" target="_blank" rel="noopener" class="text-cyan-300 hover:underline">${DATTO_CONFIG.HUGGINGFACE_ORG_URL}</a></div>
        </div>
      `,
    },
  };

  const titleEl = document.getElementById('datto-modal-title');
  const bodyEl = document.getElementById('datto-modal-body');
  const closeBtn = document.getElementById('datto-modal-close');

  const closeModal = () => modalEl.classList.add('hidden');
  closeBtn.addEventListener('click', closeModal);
  modalEl.addEventListener('click', (e) => {
    if (e.target === modalEl) closeModal();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !modalEl.classList.contains('hidden')) closeModal();
  });

  document.addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-open-modal]');
    if (!trigger) return;
    const key = trigger.getAttribute('data-open-modal');
    const content = modalCopy[key];
    if (!content) return;
    titleEl.textContent = content.title;
    bodyEl.innerHTML = content.html;
    modalEl.classList.remove('hidden');
  });
}

/**
 * Observe .reveal elements so sections animate smoothly into view.
 */
export function initScrollReveal() {
  const nodes = document.querySelectorAll('.reveal');
  if (!nodes.length) return;
  if (!('IntersectionObserver' in window)) {
    nodes.forEach((el) => el.classList.add('is-visible'));
    return;
  }
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.08, rootMargin: '0px 0px -30px 0px' }
  );
  nodes.forEach((el) => observer.observe(el));
}
