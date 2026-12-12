import { DATTO_CONFIG } from './config.js';
import { initSharedChrome, loadCatalogData, loadTelemetry, loadErratum, computeLiveWarehouseStats, showToast, escapeHtml } from './data-loader.js';

initSharedChrome('roadmap');

async function renderDynamicProgress() {
  const { targetDatasets, phase2Percent, lastUpdatedLabel } = DATTO_CONFIG.ROADMAP;

  let liveDatasets = 4;
  let totalItems = 0;
  try {
    const catalog = await loadCatalogData();
    const stats = computeLiveWarehouseStats(catalog);
    liveDatasets = stats.liveCount;
    totalItems = stats.totalItems;
  } catch {
    // Graceful fallback if JSON fails
  }

  const pct = Math.min(100, Math.round((liveDatasets / targetDatasets) * 1000) / 10);
  const visualLeft = Math.max(4, Math.min(96, pct));

  const headline = document.getElementById('harvest-headline');
  const badge = document.getElementById('harvest-updated-badge');
  const fill = document.getElementById('harvest-progress-fill');
  const floatPill = document.getElementById('harvest-float-pill');
  const phase1Badge = document.getElementById('phase1-live-badge');
  const phase1Note = document.getElementById('phase1-items-note');
  const phase2Badge = document.getElementById('phase2-badge');

  if (headline) {
    headline.textContent = `${liveDatasets.toLocaleString()} / ${targetDatasets.toLocaleString()} DATASETS LIVE (${pct}%)`;
  }
  if (badge) {
    badge.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span> ${lastUpdatedLabel}`;
  }
  if (fill) {
    requestAnimationFrame(() => {
      fill.style.width = `${Math.max(1, pct)}%`;
    });
  }
  if (floatPill) {
    floatPill.textContent = `${pct}%`;
    floatPill.style.left = `${visualLeft}%`;
  }
  if (phase1Badge) {
    phase1Badge.textContent = `● ${liveDatasets} Live Datasets`;
  }
  if (phase1Note && totalItems > 0) {
    phase1Note.textContent = `✓ ${totalItems.toLocaleString()} Live Records & Bounding Boxes • 100% MIT / Apache-2.0 / CC-BY-4.0 verified`;
  }
  if (phase2Badge) {
    phase2Badge.textContent = `⚡ IN PROGRESS • ${phase2Percent}%`;
  }
  renderPulseTelemetry(liveDatasets);
}

async function renderPulseTelemetry(liveCount) {
  const liveLabel = document.getElementById('pulse-live-label');
  const note = document.getElementById('pulse-telemetry-note');
  const erratumNote = document.getElementById('pulse-erratum-note');
  const telemetry = await loadTelemetry();
  if (telemetry && liveLabel && note) {
    liveLabel.textContent = `Now Live (${telemetry.total_live_datasets} packs)`;
    const when = String(telemetry.generated_at || '').slice(0, 10);
    note.textContent = `Live telemetry: ${Number(telemetry.total_rows).toLocaleString()} rows · ${Number(telemetry.total_annotations).toLocaleString()} annotations · ${telemetry.total_bytes_human} · revision ${telemetry.latest_revision}${when ? ` · generated ${when}` : ''}`;
  }
  const { entries } = await loadErratum();
  if (erratumNote) {
    if (!entries.length) {
      erratumNote.textContent = 'Erratum log: 0 open entries — quality accountability is public at ERRATUM_LOG.md.';
    } else {
      const open = entries.filter((e) => e.status !== 'VERIFIED').length;
      erratumNote.textContent = `Erratum log: ${open} open · ${entries.length} total entries (see ERRATUM_LOG.md).`;
      void escapeHtml;
    }
  }
}

function initCustomRequestForm() {
  const form = document.getElementById('custom-dataset-form');
  const submitBtn = document.getElementById('req-submit-btn');
  const statusEl = document.getElementById('req-status-msg');
  if (!form) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const domain = document.getElementById('req-domain').value.trim();
    const formats = document.getElementById('req-formats').value.trim();
    const contact = document.getElementById('req-contact').value.trim();

    if (!domain || !formats || !contact) {
      showToast('Please fill out all three fields before submitting.', 'error');
      return;
    }

    submitBtn.disabled = true;
    submitBtn.classList.add('opacity-70');
    statusEl.textContent = 'Sending request to Datto pipeline...';

    try {
      const response = await fetch('/api/request-dataset', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ domain, formats, contact }),
      });

      const contentType = response.headers.get('content-type') || '';
      if ([404, 405, 501].includes(response.status) || !contentType.includes('application/json')) {
        localStorage.setItem(
          `datto_req_${Date.now()}`,
          JSON.stringify({ domain, formats, contact, savedAt: new Date().toISOString() })
        );
        showToast('Preview mode: Request queued locally! Deploy with Cloudflare Pages Functions to persist in KV.', 'success');
        statusEl.textContent = 'Queued in local preview (KV active on Cloudflare Pages).';
        form.reset();
        return;
      }

      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || 'Failed to submit dataset request.');
      }

      showToast('Request received! Datto engineering will review your dataset spec.', 'success');
      statusEl.textContent = `Confirmed • Ticket #${payload.request_id || 'queued'}`;
      form.reset();
    } catch (err) {
      showToast(err.message || 'Network error while submitting request.', 'error');
      statusEl.textContent = 'Submission failed. Please retry.';
    } finally {
      submitBtn.disabled = false;
      submitBtn.classList.remove('opacity-70');
    }
  });
}

renderDynamicProgress();
initCustomRequestForm();
