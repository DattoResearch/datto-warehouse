import { DATTO_CONFIG } from './js/config.js';
import { initSharedChrome, loadCatalogData, computeLiveWarehouseStats, renderDatasetThumbnail, escapeHtml } from './js/data-loader.js';

initSharedChrome('home');

const hfLink = document.getElementById('hero-free-samples-link');
if (hfLink) hfLink.href = DATTO_CONFIG.HUGGINGFACE_ORG_URL;

function metricIconSvg(icon) {
  if (icon === 'box') {
    return '<svg class="w-3.5 h-3.5 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2z"/></svg>';
  }
  if (icon === 'flow') {
    return '<svg class="w-3.5 h-3.5 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>';
  }
  if (icon === 'users') {
    return '<svg class="w-3.5 h-3.5 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M7 7h.01M7 3h5c.512 0 1.024.195 1.414.586l7 7a2 2 0 010 2.828l-7 7a2 2 0 01-2.828 0l-7-7A1.994 1.994 0 013 12V7a4 4 0 014-4z"/></svg>';
  }
  if (icon === 'shield') {
    return '<svg class="w-3.5 h-3.5 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"/></svg>';
  }
  return '<svg class="w-3.5 h-3.5 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"/></svg>';
}

async function renderFeatured() {
  const grid = document.getElementById('featured-datasets-grid');
  try {
    const data = await loadCatalogData();
    const stats = computeLiveWarehouseStats(data);
    document.getElementById('metric-datasets').textContent = String(stats.liveCount);
    document.getElementById('metric-objects').textContent = stats.totalItems.toLocaleString();
    document.getElementById('all-access-price-label').textContent = `$${stats.allAccessPrice}`;

    const featured = data.datasets.filter((d) => d.featured).slice(0, 4);

    grid.innerHTML = featured
      .map(
        (ds) => `
      <article class="glass-card glass-card-hover rounded-2xl p-6 flex flex-col justify-between gap-5">
        <div class="flex items-start justify-between gap-4">
          <div class="space-y-2.5">
            <h3 class="text-base sm:text-lg font-bold text-white leading-snug">
              <a href="dataset.html?slug=${encodeURIComponent(ds.slug)}" class="hover:text-cyan-300 transition-colors">${escapeHtml(ds.title)}</a>
            </h3>
            <div class="flex flex-wrap items-center gap-3 text-xs text-slate-400">
              ${(ds.short_metrics || [])
                .map(
                  (m) => `
                <span class="inline-flex items-center gap-1.5">
                  ${metricIconSvg(m.icon)}
                  <span>${escapeHtml(m.text)}</span>
                </span>`
                )
                .join('')}
            </div>
          </div>
          ${renderDatasetThumbnail(ds.thumbnail_type)}
        </div>

        <div class="flex items-center justify-between gap-4 pt-2 border-t border-white/[0.06]">
          <span class="font-mono-tech text-lg sm:text-xl font-semibold text-violet-300">$${ds.price_usd}</span>
          <a href="dataset.html?slug=${encodeURIComponent(ds.slug)}" class="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm btn-secondary-glass">
            <svg class="w-3.5 h-3.5 text-cyan-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/>
            </svg>
            <span>Inspect &amp; Download</span>
          </a>
        </div>
      </article>
    `
      )
      .join('');
  } catch (err) {
    grid.innerHTML = `<div class="col-span-full glass-card rounded-2xl p-6 text-sm text-rose-300">${escapeHtml(err.message)}</div>`;
  }
}

renderFeatured();
// DATTO:GROWTH:JS:START
(function initGrowthWidgets() {
  const copyBtn = document.getElementById('copy-cli-btn');
  const snippet = document.getElementById('datto-cli-snippet');
  if (copyBtn && snippet) {
    copyBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(snippet.textContent.trim());
        const prev = copyBtn.textContent;
        copyBtn.textContent = 'Copied!';
        setTimeout(() => { copyBtn.textContent = prev; }, 1800);
      } catch (_) {
        copyBtn.textContent = 'Select & Copy Above';
      }
    });
  }

  const form = document.getElementById('custom-dataset-form');
  const statusEl = document.getElementById('req-status-msg');
  const submitBtn = document.getElementById('req-submit-btn');
  if (form && statusEl && submitBtn) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const contact = (document.getElementById('req-contact')?.value || '').trim();
      const domain = (document.getElementById('req-domain')?.value || '').trim();
      const formats = (document.getElementById('req-formats')?.value || 'Apache Parquet').trim();
      if (!contact || !domain) return;
      submitBtn.disabled = true;
      submitBtn.textContent = 'Sending...';
      statusEl.textContent = '';
      try {
        const res = await fetch('/api/request-dataset', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ contact, domain, formats }),
        });
        if (res.ok) {
          statusEl.textContent = 'Received! Our team will follow up via email.';
          statusEl.className = 'text-xs text-emerald-400';
          form.reset();
        } else {
          const err = await res.json().catch(() => ({}));
          statusEl.textContent = err.error || 'Unable to submit right now. Please try again.';
          statusEl.className = 'text-xs text-amber-400';
        }
      } catch (_) {
        statusEl.textContent = 'Network error. Please retry.';
        statusEl.className = 'text-xs text-amber-400';
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Send Request';
      }
    });
  }
})();
// DATTO:GROWTH:JS:END
