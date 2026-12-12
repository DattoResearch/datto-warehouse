import { escapeHtml } from './data-loader.js';
async function initDocs() {
  try {
    const res = await fetch('data/datasets.json');
    const data = await res.json();
    const rows = document.getElementById('docs-dataset-rows');
    const fmt = (n) => Number(n || 0).toLocaleString('en-US');
    if (rows && Array.isArray(data.datasets)) {
      rows.innerHTML = data.datasets.map((d) => `
      <tr class="border-t border-white/5">
        <td class="py-2 pr-3"><a class="text-violet-300 hover:text-violet-200" href="dataset.html?slug=${encodeURIComponent(d.slug)}">${escapeHtml(d.title)}</a></td>
        <td class="text-slate-300">${fmt(d.rows_count)}</td>
        <td class="text-slate-300">${fmt(d.annotated_count)}</td>
        <td class="text-slate-400">${escapeHtml(d.metrics?.license_label || '')}</td>
        <td class="text-slate-300">$${Number(d.price_usd || 0)}</td>
      </tr>`).join('');
    }
  } catch (err) { console.error(err); }
  document.querySelectorAll('.copy-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      await navigator.clipboard.writeText(btn.dataset.copy || '');
      const old = btn.textContent; btn.textContent = 'Copied';
      setTimeout(() => { btn.textContent = old; }, 1200);
    });
  });
}
initDocs();
