import { DATTO_CONFIG } from './config.js';
import { initSharedChrome, getDatasetBySlug, getQueryParam, escapeHtml, showToast } from './data-loader.js';

initSharedChrome('catalog');

let currentDataset = null;
let rawSchemaString = '';

function syntaxHighlightJson(obj) {
  const json = JSON.stringify(obj, null, 2);
  const escaped = escapeHtml(json);
  return escaped.replace(
    /("(\\u[a-zA-Z0-9]{4}|\\[^u]|[^\\"])*"(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)/g,
    (match) => {
      if (/^"/.test(match)) {
        if (/:$/.test(match)) {
          return `<span class="json-key">${match}</span>`;
        }
        return `<span class="json-string">${match}</span>`;
      }
      if (/true|false/.test(match)) return `<span class="json-boolean">${match}</span>`;
      if (/null/.test(match)) return `<span class="json-boolean">${match}</span>`;
      return `<span class="json-number">${match}</span>`;
    }
  );
}

function buildMockScreenMarkup(screenType) {
  if (screenType === 'botanical-vision') {
    return `
      <div class="w-full h-full min-h-[290px] sm:min-h-[360px] rounded-xl bg-gradient-to-br from-[#0c2718] via-[#123d23] to-[#081a10] border border-emerald-400/20 flex items-center justify-center relative overflow-hidden">
        <svg viewBox="0 0 600 340" class="w-full max-w-lg h-auto opacity-90">
          <defs>
            <linearGradient id="leafGrad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#22c55e" stop-opacity="0.55"/>
              <stop offset="100%" stop-color="#15803d" stop-opacity="0.75"/>
            </linearGradient>
          </defs>
          <path d="M120 275 C150 95, 345 45, 485 78 C455 235, 290 305, 120 275 Z" fill="url(#leafGrad)" stroke="#4ade80" stroke-width="2.5"/>
          <path d="M132 268 Q305 170 468 88" stroke="#86efac" stroke-width="2" fill="none"/>
          <path d="M220 218 L185 155 M290 176 L260 112 M360 142 L335 90 M240 206 L310 232 M310 166 L385 186" stroke="#86efac" stroke-opacity="0.55" stroke-width="1.5"/>
          <circle cx="245" cy="148" r="20" fill="#a16207" fill-opacity="0.65" stroke="#facc15" stroke-width="1.5" stroke-dasharray="4 3"/>
          <circle cx="268" cy="160" r="11" fill="#854d0e" fill-opacity="0.7"/>
        </svg>
      </div>`;
  }

  if (screenType === 'quant-terminal') {
    return `
      <div class="w-full h-full min-h-[290px] sm:min-h-[360px] rounded-xl bg-[#0b1122] border border-white/10 p-4 flex flex-col justify-between gap-4">
        <div class="flex items-center justify-between text-xs font-mono-tech text-slate-300 border-b border-white/10 pb-2">
          <span>SOL / USDT • PERP BASIS</span>
          <span class="text-emerald-400">$184.42 (+4.21 bps)</span>
        </div>
        <svg viewBox="0 0 600 180" class="w-full h-44">
          <polyline fill="none" stroke="#22d3ee" stroke-width="2.5" points="10,140 70,128 130,132 190,98 250,104 310,64 370,72 430,40 490,52 570,26"/>
          <polyline fill="none" stroke="#a78bfa" stroke-width="2" stroke-dasharray="5 4" points="10,148 70,142 130,138 190,124 250,118 310,96 370,88 430,74 490,66 570,54"/>
        </svg>
        <div class="grid grid-cols-3 gap-3 text-[11px] font-mono-tech">
          <div class="p-2.5 rounded-lg bg-white/[0.03] border border-white/10 text-slate-300">Bid Depth: $1.42M</div>
          <div class="p-2.5 rounded-lg bg-white/[0.03] border border-white/10 text-slate-300">Ask Depth: $980K</div>
          <div class="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-400/25 text-emerald-300">Imbalance: +0.63</div>
        </div>
      </div>`;
  }

  if (screenType === 'mcp-json') {
    return `
      <div class="w-full h-full min-h-[290px] sm:min-h-[360px] rounded-xl bg-[#0a0f1f] border border-white/10 p-5 font-mono-tech text-xs text-slate-300 space-y-3">
        <div class="text-cyan-300 font-semibold">// Verified MCP Manifest Registry</div>
        <div class="p-3 rounded-lg bg-white/[0.03] border border-white/10 space-y-1">
          <div class="text-violet-300">tool: "query_readonly"</div>
          <div class="text-slate-400">transport: stdio | streamable_http</div>
        </div>
        <div class="p-3 rounded-lg bg-white/[0.03] border border-white/10 space-y-1 text-slate-400">
          <div>"type": "object",</div>
          <div>"required": ["sql"],</div>
          <div>"properties": { "sql": { "type": "string" }, "limit": { "type": "integer" } }</div>
        </div>
      </div>`;
  }

  if (screenType === 'cookie-modal') {
    return `
      <div class="w-full h-full min-h-[290px] sm:min-h-[360px] rounded-xl bg-[#0e1428] border border-white/10 p-6 flex items-center justify-center relative">
        <div class="space-y-3 w-full opacity-35 pointer-events-none">
          <div class="h-5 w-1/2 rounded bg-slate-600"></div>
          <div class="h-3 w-full rounded bg-slate-700"></div>
          <div class="h-3 w-5/6 rounded bg-slate-700"></div>
          <div class="h-28 w-full rounded bg-slate-800"></div>
        </div>
        <div class="absolute inset-0 bg-black/45 flex items-center justify-center p-4">
          <div class="w-full max-w-md rounded-xl bg-[#131b33] border border-white/15 p-5 space-y-4 shadow-2xl">
            <div class="flex items-center justify-between">
              <span class="text-sm font-bold text-white">We value your privacy</span>
              <span class="text-slate-400 text-sm">×</span>
            </div>
            <p class="text-xs text-slate-400">Manage consent preferences or reject non-essential analytics trackers.</p>
            <div class="flex items-center gap-3 pt-1">
              <span class="flex-1 text-center py-2 rounded-lg bg-white/5 border border-white/15 text-xs text-slate-300">Reject Non-Essential</span>
              <span class="flex-1 text-center py-2 rounded-lg bg-violet-600 text-xs font-semibold text-white">Accept All</span>
            </div>
          </div>
        </div>
      </div>`;
  }

  if (screenType === 'saas-form') {
    return `
      <div class="w-full h-full min-h-[290px] sm:min-h-[360px] rounded-xl bg-[#0e1428] border border-white/10 p-5 sm:p-7 flex flex-col justify-between">
        <div class="max-w-lg mx-auto w-full space-y-4">
          <div class="text-sm font-bold text-white">Configure Organization SAML SSO</div>
          <div class="space-y-1.5">
            <div class="text-[11px] text-slate-400">Identity Provider</div>
            <div class="px-3 py-2 rounded-lg bg-[#080c19] border border-white/15 text-xs text-slate-200">Okta Enterprise SAML 2.0</div>
          </div>
          <div class="space-y-1.5">
            <div class="text-[11px] text-slate-400">Metadata XML URL</div>
            <div class="px-3 py-2 rounded-lg bg-[#080c19] border border-white/15 text-xs font-mono-tech text-cyan-300">https://acme.okta.com/app/metadata</div>
          </div>
          <div class="flex justify-end pt-2">
            <span class="px-4 py-2 rounded-lg bg-violet-600 text-xs font-semibold text-white">Verify &amp; Save SAML</span>
          </div>
        </div>
      </div>`;
  }

  // Default: rich SaaS CRM Dashboard mockup matching the reference screenshot
  return `
    <div class="w-full h-full bg-[#0b1122] grid grid-cols-12 overflow-hidden">
      <div class="col-span-3 border-r border-white/[0.07] p-3.5 space-y-2.5 bg-[#090e1c]">
        <div class="text-[11px] font-bold text-white pb-1.5">Acme CRM</div>
        <div data-bbox-target="el_04" class="px-2.5 py-1.5 rounded bg-violet-500/20 text-[11px] text-violet-200 font-medium">Dashboard</div>
        <div class="px-2.5 py-1 text-[11px] text-slate-400">Customers</div>
        <div class="px-2.5 py-1 text-[11px] text-slate-400">Reports</div>
        <div class="px-2.5 py-1 text-[11px] text-slate-400">Invoices</div>
        <div class="px-2.5 py-1 text-[11px] text-slate-400">Settings</div>
      </div>
      <div class="col-span-9 p-4 sm:p-5 space-y-4">
        <div class="flex items-center justify-between gap-3">
          <div data-bbox-target="el_02" class="flex-1 max-w-xs px-3 py-1.5 rounded-lg bg-white/[0.04] border border-white/10 text-[11px] text-slate-400">Search customers, orders...</div>
          <div data-bbox-target="el_01" class="px-3.5 py-1.5 rounded-lg bg-blue-600 text-[11px] font-semibold text-white shrink-0">Checkout</div>
        </div>
        <div class="grid grid-cols-3 gap-2.5">
          <div class="p-2.5 rounded-lg bg-white/[0.03] border border-white/[0.07]">
            <div class="text-[10px] text-slate-400">MRR</div>
            <div class="text-xs font-bold text-white mt-0.5">$48,290</div>
          </div>
          <div class="p-2.5 rounded-lg bg-white/[0.03] border border-white/[0.07]">
            <div class="text-[10px] text-slate-400">Active Seats</div>
            <div class="text-xs font-bold text-white mt-0.5">1,420</div>
          </div>
          <div class="p-2.5 rounded-lg bg-white/[0.03] border border-white/[0.07]">
            <div class="text-[10px] text-slate-400">Conversion</div>
            <div class="text-xs font-bold text-emerald-400 mt-0.5">+14.2%</div>
          </div>
        </div>
        <div class="rounded-lg bg-white/[0.02] border border-white/[0.07] p-3.5 space-y-2.5">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-semibold text-white">Market Summary</span>
            <span data-bbox-target="el_03" class="px-2.5 py-1 rounded bg-cyan-500/20 border border-cyan-400/40 text-[10px] font-medium text-cyan-200 shrink-0">Export CSV Report</span>
          </div>
          <div class="space-y-1.5 text-[10px] text-slate-400 font-mono-tech">
            <div class="flex justify-between"><span>Enterprise Renewal</span><span class="text-emerald-300">Completed</span></div>
            <div class="flex justify-between"><span>Cloud Sync Quota</span><span class="text-cyan-300">$4,120.00</span></div>
          </div>
        </div>
      </div>
    </div>`;
}

function renderInteractivePreview(ds) {
  const urlEl = document.getElementById('preview-browser-url');
  const canvasEl = document.getElementById('preview-canvas');
  const calloutEl = document.getElementById('preview-datto-callout');
  const inspectorLabel = document.getElementById('inspector-el-label');
  const inspectorBbox = document.getElementById('inspector-bbox');
  const inspectorPrompt = document.getElementById('inspector-prompt');

  const screen = ds.preview_screen || { url: 'https://app.datto.cloud/dashboard', callout_count: 24, type: 'crm-dashboard' };
  const boxes = ds.preview_boxes || [];

  // Real sample image shipped with the pack (assets/previews/<slug>-preview.webp)
  if (ds.preview_image && !boxes.length) {
    urlEl.textContent = `sample: ${ds.preview_image.replace('assets/previews/', '')}`;
    calloutEl.textContent = `Real sample from this pack — ${Number(ds.rows_count || 0).toLocaleString('en-US')} rows, ${Number(ds.annotated_count || 0).toLocaleString('en-US')} annotations`;
    canvasEl.innerHTML = `
      <img src="${ds.preview_image}" alt="Sample frame from ${escapeHtml(ds.title)}"
           class="w-full h-full object-contain bg-[#05070f]" loading="lazy" />
      <div class="absolute bottom-2 left-2 px-2 py-1 rounded bg-black/70 text-[10px] text-cyan-200 font-mono-tech">
        verified sample · ${escapeHtml(ds.metrics?.size_label || '')}
      </div>`;
    if (inspectorLabel) inspectorLabel.textContent = 'sample_preview';
    if (inspectorBbox) inspectorBbox.textContent = '0-1000 normalized';
    if (inspectorPrompt) inspectorPrompt.textContent = ds.task || 'Inspect the pack schema below.';
    return;
  }

  urlEl.textContent = screen.url;
  calloutEl.textContent = `Datto labeled ${screen.callout_count} interactive elements here!`;

  const boxesHtml = boxes
    .map((box, idx) => {
      const colorClass = box.color === 'purple' ? 'bbox-purple' : box.color === 'emerald' ? 'bbox-emerald' : '';
      const activeClass = idx === 0 ? 'is-active' : '';
      const rightEdge = parseFloat(box.style.left) >= 55 ? 'bbox-tag-right' : '';
      return `
        <button
          type="button"
          data-box-index="${idx}"
          data-box-id="${escapeHtml(box.id)}"
          class="bbox-overlay ${colorClass} ${rightEdge} ${activeClass}"
          style="top:${box.style.top};left:${box.style.left};width:${box.style.width};height:${box.style.height};"
          aria-label="${escapeHtml(box.label)}"
        >
          <span class="bbox-tag">[${escapeHtml(box.id)}: ${escapeHtml(box.label)}]</span>
        </button>`;
    })
    .join('');

  canvasEl.innerHTML = `${buildMockScreenMarkup(screen.type)}${boxesHtml}`;

  function syncDomGroundedBoxes() {
    const canvasRect = canvasEl.getBoundingClientRect();
    if (!canvasRect.width || !canvasRect.height) return;
    canvasEl.querySelectorAll('.bbox-overlay').forEach((overlay) => {
      const id = overlay.getAttribute('data-box-id');
      const target = canvasEl.querySelector(`[data-bbox-target="${id}"]`);
      if (!target) return;
      const tRect = target.getBoundingClientRect();
      const pad = 3;
      overlay.style.left = `${tRect.left - canvasRect.left - pad}px`;
      overlay.style.top = `${tRect.top - canvasRect.top - pad}px`;
      overlay.style.width = `${tRect.width + pad * 2}px`;
      overlay.style.height = `${tRect.height + pad * 2}px`;
      overlay.classList.toggle('bbox-tag-right', tRect.left - canvasRect.left > canvasRect.width * 0.55);
    });
  }

  requestAnimationFrame(syncDomGroundedBoxes);
  window.addEventListener('resize', syncDomGroundedBoxes);

  function selectBox(idx) {
    const box = boxes[idx];
    if (!box) return;
    canvasEl.querySelectorAll('.bbox-overlay').forEach((el, i) => {
      el.classList.toggle('is-active', i === idx);
    });
    inspectorLabel.textContent = `[${box.id}] ${box.label}`;
    inspectorBbox.textContent = `BBox: [${box.bbox_normalized_1000.join(', ')}]`;
    inspectorPrompt.textContent = `Prompt: "${box.prompt}"`;
  }

  if (boxes.length) selectBox(0);

  canvasEl.querySelectorAll('.bbox-overlay').forEach((btn) => {
    const idx = parseInt(btn.getAttribute('data-box-index'), 10);
    btn.addEventListener('mouseenter', () => selectBox(idx));
    btn.addEventListener('click', () => selectBox(idx));
  });
}

function initSchemaTabs() {
  const btnSchema = document.getElementById('tab-btn-schema');
  const btnColumns = document.getElementById('tab-btn-columns');
  const panelSchema = document.getElementById('tab-panel-schema');
  const panelColumns = document.getElementById('tab-panel-columns');

  function activate(tab) {
    const isSchema = tab === 'schema';
    btnSchema.setAttribute('aria-selected', String(isSchema));
    btnColumns.setAttribute('aria-selected', String(!isSchema));

    btnSchema.className = isSchema
      ? 'pb-3 text-xs sm:text-sm font-semibold text-white border-b-2 border-cyan-400 cursor-pointer bg-transparent'
      : 'pb-3 text-xs sm:text-sm font-medium text-slate-400 hover:text-white border-b-2 border-transparent cursor-pointer bg-transparent';
    btnColumns.className = !isSchema
      ? 'pb-3 text-xs sm:text-sm font-semibold text-white border-b-2 border-cyan-400 cursor-pointer bg-transparent'
      : 'pb-3 text-xs sm:text-sm font-medium text-slate-400 hover:text-white border-b-2 border-transparent cursor-pointer bg-transparent';

    panelSchema.classList.toggle('hidden', !isSchema);
    panelColumns.classList.toggle('hidden', isSchema);
  }

  btnSchema.addEventListener('click', () => activate('schema'));
  btnColumns.addEventListener('click', () => activate('columns'));

  document.getElementById('copy-schema-btn').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(rawSchemaString);
      showToast('Schema JSON copied to clipboard!', 'success');
    } catch {
      showToast('Unable to copy automatically — please copy from the code block.', 'error');
    }
  });
}

async function initDatasetPage() {
  const slug = getQueryParam('slug', 'web-ui-grounding-core');
  try {
    const { item } = await getDatasetBySlug(slug);
    currentDataset = item;

    document.title = `${item.title} — Datto Data Warehouse`;
    document.getElementById('bc-pillar').textContent = item.pillar;
    document.getElementById('bc-title').textContent = item.title;
    document.getElementById('ds-badge').textContent = item.badge || item.pillar.toUpperCase();
    document.getElementById('ds-title').textContent = item.title;
    document.getElementById('ds-description').textContent = item.description;

    const metrics = item.metrics || {};
    const pills = [
      metrics.rows_label,
      metrics.elements_label,
      metrics.coords_label,
      metrics.format_label ? `Format: ${metrics.format_label}` : '',
      metrics.license_label ? `License: ${metrics.license_label}` : '',
      metrics.size_label ? `Size: ${metrics.size_label}` : '',
    ].filter(Boolean);

    document.getElementById('ds-meta-pills').innerHTML = pills
      .map(
        (p) =>
          `<span class="px-3 py-1 rounded-lg glass-pill text-xs text-slate-200 font-medium">${escapeHtml(p)}</span>`
      )
      .join('');

    document.getElementById('ds-price-display').textContent = `$${item.price_usd} USD / ${item.price_usd} USDT`;
    document.getElementById('ds-buy-btn').href = `checkout.html?slug=${encodeURIComponent(item.slug)}`;
    document.getElementById('ds-sample-btn').href = item.hf_sample_url || DATTO_CONFIG.HUGGINGFACE_ORG_URL;

    renderInteractivePreview(item);
    injectDatasetJsonLd(item);

    rawSchemaString = JSON.stringify(item.sample_schema || {}, null, 2);
    document.getElementById('schema-json-pre').innerHTML = syntaxHighlightJson(item.sample_schema || {});
    document.getElementById('meta-distribution').textContent = item.distribution || 'Multi-environment balanced split';
    document.getElementById('meta-domains').textContent = item.domains || 'Production AI & Agent Benchmarks';
    document.getElementById('meta-annotations').textContent = item.annotations || 'bounding boxes, labels, metadata';

    document.getElementById('columns-table-body').innerHTML = (item.columns || [])
      .map(
        (col) => `
        <tr>
          <td class="py-3 pr-4 font-mono-tech text-cyan-300 font-medium">${escapeHtml(col.name)}</td>
          <td class="py-3 pr-4 font-mono-tech text-violet-300">${escapeHtml(col.type)}</td>
          <td class="py-3 text-slate-300">${escapeHtml(col.desc)}</td>
        </tr>`
      )
      .join('');

    document.getElementById('ds-benefits-grid').innerHTML = (item.benefits || [])
      .map(
        (b) => `
        <article class="glass-card glass-card-hover rounded-2xl p-5 space-y-2">
          <h3 class="text-sm sm:text-base font-bold text-white">${escapeHtml(b.title)}</h3>
          <p class="text-xs sm:text-sm text-slate-400 leading-relaxed">${escapeHtml(b.desc)}</p>
        </article>`
      )
      .join('');

    document.getElementById('ds-faq-list').innerHTML = (item.faqs || [])
      .map(
        (f) => `
        <div class="glass-card rounded-xl px-5 py-3.5">
          <span class="font-bold text-white">${escapeHtml(f.q)}:</span>
          <span class="text-slate-300 ml-1">${escapeHtml(f.a)}</span>
        </div>`
      )
      .join('');

    initSchemaTabs();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

function injectDatasetJsonLd(ds) {
  const existing = document.getElementById('dataset-jsonld');
  if (existing) existing.remove();
  const payload = {
    '@context': 'https://schema.org',
    '@type': 'Dataset',
    name: ds.title,
    description: ds.description,
    url: `https://datto-warehouse.pages.dev/dataset.html?slug=${encodeURIComponent(ds.slug)}`,
    license: ds.metrics?.license_label,
    creator: { '@type': 'Organization', name: 'Datto Data Warehouse', url: 'https://datto-warehouse.pages.dev' },
    keywords: [ds.pillar, 'computer vision', 'visual grounding', 'parquet'],
    variableMeasured: `${Number(ds.rows_count || 0).toLocaleString('en-US')} rows`,
    distribution: {
      '@type': 'DataDownload',
      encodingFormat: 'application/vnd.apache.parquet',
      contentUrl: `https://datto-warehouse.pages.dev/api/download`,
    },
    offers: {
      '@type': 'Offer',
      price: Number(ds.price_usd || 0),
      priceCurrency: 'USD',
      availability: 'https://schema.org/InStock',
      url: `https://datto-warehouse.pages.dev/checkout.html?slug=${encodeURIComponent(ds.slug)}`,
    },
  };
  const tag = document.createElement('script');
  tag.type = 'application/ld+json';
  tag.id = 'dataset-jsonld';
  tag.textContent = JSON.stringify(payload);
  document.head.appendChild(tag);
}

initDatasetPage();
