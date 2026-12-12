import html, json, os, re, subprocess

with open("data/datasets.json", "r", encoding="utf-8") as f:
    data = json.load(f)

bundles = data.get("bundles", [])
# Put domain bundles first, All-Access Vault highlighted
ordered = [b for b in bundles if b.get("slug") != "all-access-pass"] + [b for b in bundles if b.get("slug") == "all-access-pass"]

cards_html = []
for b in ordered:
    slug = html.escape(b.get("slug", ""), quote=True)
    title = html.escape(b.get("title", slug))
    price = b.get("price_usd", "")
    n_packs = len(b.get("included_slugs", []))
    is_aa = b.get("slug") == "all-access-pass"
    ring = "border-violet-400/70 bg-violet-950/30 shadow-lg shadow-violet-500/10" if is_aa else "border-white/10 bg-white/[0.03] hover:border-violet-400/40"
    badge = '<span class="inline-block text-[11px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-violet-500/20 text-violet-200 border border-violet-400/30 mb-3">Best Value &bull; Full Vault</span>' if is_aa else f'<span class="inline-block text-[11px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-white/5 text-slate-300 border border-white/10 mb-3">{n_packs} Parquet Packs</span>'
    btn_cls = "bg-violet-500 hover:bg-violet-400 text-white" if is_aa else "bg-white/10 hover:bg-white/20 text-white"
    cards_html.append(f"""
        <div class="rounded-2xl border {ring} p-6 flex flex-col justify-between transition">
          <div>
            {badge}
            <h3 class="text-lg font-semibold text-white leading-snug">{title}</h3>
            <p class="mt-2 text-sm text-slate-400">{n_packs} curated Apache Parquet packs with companion manifests, SHA-256 checksums, and instant Cloudflare R2 delivery.</p>
          </div>
          <div class="mt-6 pt-4 border-t border-white/10 flex items-center justify-between gap-3">
            <div>
              <span class="text-2xl font-bold text-white">${price}</span>
              <span class="text-xs text-slate-400 ml-1">USD one-time</span>
            </div>
            <a href="checkout.html?slug={slug}" class="px-4 py-2 rounded-xl text-sm font-semibold {btn_cls} transition whitespace-nowrap">Get Bundle &rarr;</a>
          </div>
        </div>""")

section_html = f"""
    <!-- DATTO:GROWTH:START -->
    <section id="growth-bundles-cli" class="max-w-7xl mx-auto px-6 py-20 space-y-16">
      <div>
        <div class="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
          <div>
            <p class="text-xs font-semibold uppercase tracking-widest text-violet-400">Domain Bundles &amp; Full Vault</p>
            <h2 class="mt-2 text-3xl md:text-4xl font-bold text-white tracking-tight">Scale Training Faster with Vertical Bundles</h2>
            <p class="mt-2 text-slate-400 max-w-2xl">Save substantially over individual packs ($39&ndash;$89 each). Instant private Cloudflare R2 download via PayPal or Solana USDC/USDT. All sales final, backed by direct schema &amp; data remediation.</p>
          </div>
          <a href="catalog.html" class="text-sm font-semibold text-violet-300 hover:text-violet-200 whitespace-nowrap">Browse all 26 packs &rarr;</a>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {''.join(cards_html)}
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 items-stretch">
        <div class="rounded-2xl border border-white/10 bg-white/[0.03] p-7 flex flex-col justify-between">
          <div>
            <p class="text-xs font-semibold uppercase tracking-widest text-violet-400">Developer CLI (Lane B)</p>
            <h3 class="mt-2 text-2xl font-bold text-white">Inspect 20-Row Previews Before Buying</h3>
            <p class="mt-2 text-sm text-slate-400">Use our open Python CLI to list all 26 packs, inspect Parquet schemas, and pull login-free 20-row samples directly into your training environment.</p>
            <div class="mt-5 rounded-xl bg-black/50 border border-white/10 p-4 font-mono text-xs md:text-sm text-slate-200 overflow-x-auto">
              <pre id="datto-cli-snippet" class="m-0 leading-relaxed">pip install datto-data
datto-data list
datto-data preview web-ui-grounding-core --rows 20</pre>
            </div>
          </div>
          <div class="mt-5 flex flex-wrap items-center gap-3">
            <button type="button" id="copy-cli-btn" class="px-4 py-2 rounded-xl bg-violet-500 hover:bg-violet-400 text-white text-sm font-semibold transition">Copy CLI Commands</button>
            <a href="docs.html" class="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-white text-sm font-semibold transition">Read CLI &amp; Schema Docs</a>
            <a href="feed.xml" class="text-xs text-slate-400 hover:text-violet-300 ml-auto">RSS Feed</a>
          </div>
        </div>

        <div class="rounded-2xl border border-white/10 bg-white/[0.03] p-7">
          <p class="text-xs font-semibold uppercase tracking-widest text-violet-400">Custom Pipeline &amp; Pack Alerts</p>
          <h3 class="mt-2 text-2xl font-bold text-white">Request a Custom Parquet Dataset</h3>
          <p class="mt-2 text-sm text-slate-400">Need a specific vertical, coordinate schema, or notification when new packs drop? Send your target spec directly to our data engineering queue.</p>
          <form id="custom-dataset-form" class="mt-5 space-y-3">
            <div>
              <label for="req-contact" class="block text-xs font-medium text-slate-300 mb-1">Work Email</label>
              <input id="req-contact" name="contact" type="email" required placeholder="engineer@company.com" class="w-full rounded-xl bg-black/40 border border-white/15 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-violet-400" />
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="req-domain" class="block text-xs font-medium text-slate-300 mb-1">Target Domain / Task</label>
                <input id="req-domain" name="domain" type="text" required placeholder="e.g. Mobile UI, Robotics, CAD" class="w-full rounded-xl bg-black/40 border border-white/15 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-violet-400" />
              </div>
              <div>
                <label for="req-formats" class="block text-xs font-medium text-slate-300 mb-1">Preferred Format</label>
                <select id="req-formats" name="formats" class="w-full rounded-xl bg-black/60 border border-white/15 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:border-violet-400">
                  <option value="Apache Parquet">Apache Parquet</option>
                  <option value="Parquet + JSONL">Parquet + JSONL</option>
                  <option value="WebDataset + Parquet">WebDataset + Parquet</option>
                </select>
              </div>
            </div>
            <div class="pt-1 flex items-center gap-3">
              <button type="submit" id="req-submit-btn" class="px-5 py-2.5 rounded-xl bg-violet-500 hover:bg-violet-400 text-white text-sm font-semibold transition">Send Request</button>
              <span id="req-status-msg" class="text-xs text-slate-400" role="status" aria-live="polite"></span>
            </div>
          </form>
        </div>
      </div>
    </section>
    <!-- DATTO:GROWTH:END -->
  </main>"""

idx = open("index.html", "r", encoding="utf-8").read()
idx = re.sub(r"\n?\s*<!-- DATTO:GROWTH:START -->.*?<!-- DATTO:GROWTH:END -->\s*", "\n  ", idx, flags=re.S)
assert "</main>" in idx, "Missing </main> in index.html"
idx = idx.replace("</main>", section_html, 1)
with open("index.html", "w", encoding="utf-8") as f:
    f.write(idx)

# Append CSP-safe handlers to js/home.js (idempotent)
js_block = r"""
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
"""

hjs = open("js/home.js", "r", encoding="utf-8").read()
hjs = re.sub(r"\n?// DATTO:GROWTH:JS:START.*?// DATTO:GROWTH:JS:END\s*", "\n", hjs, flags=re.S)
hjs = hjs.rstrip() + "\n" + js_block.lstrip()
with open("js/home.js", "w", encoding="utf-8") as f:
    f.write(hjs)

js_ok = subprocess.call(["node", "--check", "js/home.js"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
print(f"GROWTH_OK BUNDLES={len(ordered)} HOME_JS_OK={js_ok}")
