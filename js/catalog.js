import { initSharedChrome, loadCatalogData, escapeHtml, getQueryParam, setQueryParam } from './data-loader.js';

initSharedChrome('catalog');

const PAGE_SIZE = 6;
let allDatasets = [];
let activePillar = getQueryParam('pillar', 'All Pillars');
let searchQuery = getQueryParam('q', '');
let currentPage = Math.max(1, parseInt(getQueryParam('page', '1'), 10) || 1);

const searchInput = document.getElementById('catalog-search-input');
const pillarButtons = Array.from(document.querySelectorAll('.pillar-pill'));
const counterEl = document.getElementById('catalog-result-counter');
const clearBtn = document.getElementById('clear-filters-btn');
const gridEl = document.getElementById('catalog-grid');
const paginationEl = document.getElementById('catalog-pagination');

const PILLAR_BADGE_COLORS = {
  'UI GROUNDING': 'border-violet-400/35 bg-violet-500/15 text-violet-300',
  'ENTERPRISE SAAS': 'border-indigo-400/35 bg-indigo-500/15 text-indigo-300',
  'COMPUTER VISION': 'border-emerald-400/35 bg-emerald-500/15 text-emerald-300',
  'EDGE CASES': 'border-amber-400/35 bg-amber-500/15 text-amber-300',
  'MCP & AGENTS': 'border-cyan-400/35 bg-cyan-500/15 text-cyan-300',
  'WEB3 & QUANT': 'border-sky-400/35 bg-sky-500/15 text-sky-300',
  'MOBILE UI': 'border-violet-400/35 bg-violet-500/15 text-violet-300',
  'DOCUMENT AI': 'border-teal-400/35 bg-teal-500/15 text-teal-300',
  'CLI & DEVOPS': 'border-cyan-400/35 bg-cyan-500/15 text-cyan-300',
};

function updatePillarButtonStyles() {
  pillarButtons.forEach((btn) => {
    const pillar = btn.getAttribute('data-pillar');
    const isActive = pillar === activePillar;
    btn.className = isActive
      ? 'pillar-pill px-4 py-1.5 rounded-full text-xs sm:text-sm font-semibold btn-primary-gradient cursor-pointer'
      : 'pillar-pill px-4 py-1.5 rounded-full text-xs sm:text-sm font-medium glass-pill text-slate-300 hover:text-white hover:border-violet-400/45 cursor-pointer transition-all';
    btn.setAttribute('aria-selected', String(isActive));
  });
}

function getFilteredDatasets() {
  const q = searchQuery.trim().toLowerCase();
  return allDatasets.filter((ds) => {
    const matchesPillar = activePillar === 'All Pillars' || ds.pillar === activePillar;
    if (!matchesPillar) return false;
    if (!q) return true;
    const haystack = [
      ds.title,
      ds.pillar,
      ds.sub_pillar,
      ds.summary,
      ds.description,
      ds.domains,
      ...(ds.formats || []),
    ]
      .join(' ')
      .toLowerCase();
    return haystack.includes(q);
  });
}

function renderCards(items) {
  if (!items.length) {
    gridEl.innerHTML = `
      <div class="col-span-full glass-card rounded-2xl p-10 text-center space-y-3">
        <p class="text-base font-bold text-white">No datasets matched your filter</p>
        <p class="text-sm text-slate-400">Try clearing the search query or selecting All Pillars.</p>
      </div>`;
    return;
  }

  gridEl.innerHTML = items
    .map((ds) => {
      const subBadge = ds.sub_pillar || ds.pillar.toUpperCase();
      const badgeStyle = PILLAR_BADGE_COLORS[subBadge] || 'border-violet-400/35 bg-violet-500/15 text-violet-300';
      const formatsHtml = (ds.formats || [])
        .map(
          (fmt) =>
            `<span class="px-2.5 py-0.5 rounded-md bg-white/[0.04] border border-white/10 font-mono-tech text-[11px] text-slate-300">${escapeHtml(fmt)}</span>`
        )
        .join('');

      return `
        <article class="glass-card glass-card-hover rounded-2xl p-6 flex flex-col justify-between gap-5">
          <div class="space-y-3">
            <span class="inline-block px-2.5 py-0.5 rounded-full border text-[10px] font-bold tracking-wider uppercase ${badgeStyle}">
              ${escapeHtml(subBadge)}
            </span>
            <h2 class="text-lg font-bold text-white leading-snug">
              <a href="dataset.html?slug=${encodeURIComponent(ds.slug)}" class="hover:text-cyan-300 transition-colors">
                ${escapeHtml(ds.title)}
              </a>
            </h2>
            <p class="text-xs sm:text-sm text-slate-400 leading-relaxed">
              ${escapeHtml(ds.summary)}
            </p>
            <div class="flex flex-wrap items-center gap-1.5 pt-0.5">
              ${formatsHtml}
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-white/[0.06]">
            <span class="font-mono-tech text-xl font-bold text-[#38BDF8]">$${ds.price_usd}</span>
            <div class="flex items-center gap-2.5">
              <a href="dataset.html?slug=${encodeURIComponent(ds.slug)}" class="px-3.5 py-2 rounded-lg text-xs btn-secondary-glass">
                Inspect Schema
              </a>
              <a href="checkout.html?slug=${encodeURIComponent(ds.slug)}" class="px-4 py-2 rounded-lg text-xs btn-primary-gradient">
                Buy &amp; Download
              </a>
            </div>
          </div>
        </article>
      `;
    })
    .join('');
}

function renderPagination(totalItems) {
  const totalPages = Math.max(1, Math.ceil(totalItems / PAGE_SIZE));
  if (currentPage > totalPages) currentPage = totalPages;

  if (totalItems <= PAGE_SIZE) {
    paginationEl.innerHTML = '';
    return;
  }

  const prevDisabled = currentPage <= 1;
  const nextDisabled = currentPage >= totalPages;

  let buttonsHtml = `
    <button type="button" data-page="${currentPage - 1}" ${prevDisabled ? 'disabled' : ''}
      class="px-3.5 py-2 rounded-lg text-xs font-medium border border-white/10 bg-[#0b1020] ${prevDisabled ? 'text-slate-600 cursor-not-allowed' : 'text-slate-300 hover:border-violet-400/50 hover:text-white cursor-pointer'}">
      Previous
    </button>
  `;

  for (let p = 1; p <= totalPages; p++) {
    const isCurrent = p === currentPage;
    buttonsHtml += `
      <button type="button" data-page="${p}"
        class="w-9 h-9 rounded-lg text-xs font-semibold transition-all cursor-pointer ${isCurrent ? 'btn-primary-gradient text-white' : 'border border-white/10 bg-[#0b1020] text-slate-300 hover:border-violet-400/50 hover:text-white'}">
        ${p}
      </button>
    `;
  }

  buttonsHtml += `
    <button type="button" data-page="${currentPage + 1}" ${nextDisabled ? 'disabled' : ''}
      class="px-3.5 py-2 rounded-lg text-xs font-medium border border-white/10 bg-[#0b1020] ${nextDisabled ? 'text-slate-600 cursor-not-allowed' : 'text-slate-300 hover:border-violet-400/50 hover:text-white cursor-pointer'}">
      Next
    </button>
  `;

  paginationEl.innerHTML = buttonsHtml;
}

function renderCatalog() {
  updatePillarButtonStyles();

  const filtered = getFilteredDatasets();
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  if (currentPage > totalPages) currentPage = 1;

  const start = (currentPage - 1) * PAGE_SIZE;
  const pageItems = filtered.slice(start, start + PAGE_SIZE);

  counterEl.textContent = `Showing ${pageItems.length} of ${filtered.length} datasets (535+ total warehouse) • Filter: ${activePillar}`;
  clearBtn.classList.toggle('hidden', activePillar === 'All Pillars' && !searchQuery.trim());

  renderCards(pageItems);
  renderPagination(filtered.length);

  setQueryParam('pillar', activePillar === 'All Pillars' ? '' : activePillar);
  setQueryParam('q', searchQuery.trim());
  setQueryParam('page', currentPage > 1 ? String(currentPage) : '');
}

// Event Listeners
let debounceTimer = null;
searchInput.value = searchQuery;
searchInput.addEventListener('input', (e) => {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    searchQuery = e.target.value;
    currentPage = 1;
    renderCatalog();
  }, 180);
});

pillarButtons.forEach((btn) => {
  btn.addEventListener('click', () => {
    activePillar = btn.getAttribute('data-pillar');
    currentPage = 1;
    renderCatalog();
  });
});

clearBtn.addEventListener('click', () => {
  activePillar = 'All Pillars';
  searchQuery = '';
  searchInput.value = '';
  currentPage = 1;
  renderCatalog();
});

paginationEl.addEventListener('click', (e) => {
  const btn = e.target.closest('button[data-page]');
  if (!btn || btn.disabled) return;
  const nextPage = parseInt(btn.getAttribute('data-page'), 10);
  if (!Number.isNaN(nextPage)) {
    currentPage = nextPage;
    renderCatalog();
    gridEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
});

// Initialize
loadCatalogData()
  .then((data) => {
    allDatasets = data.datasets || [];
    renderCatalog();
  })
  .catch((err) => {
    gridEl.innerHTML = `<div class="col-span-full glass-card rounded-2xl p-6 text-sm text-rose-300">${escapeHtml(err.message)}</div>`;
  });
