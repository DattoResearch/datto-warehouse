# OVERNIGHT REPORT — Datto Data Warehouse CV marathon

_Run: 2026-12-08 (Hermes / Cashflow2 profile). Autonomous, phases 1–6._

## 1. What shipped

- **12 Computer Vision / Visual Grounding packs** live (R2 private + Hugging Face public sample + WebP preview ≤80 KB).
- **6,065 rows**, **42,030 annotations**, **286.6 MB** of Parquet.
- **All-Access bundle** rebuilt: `all-access-pass.parquet` (240 sample rows, 98,676 bytes) uploaded to R2, byte-verified.
- Site: **https://datto-warehouse.pages.dev** — new pages `docs.html`, `terms.html`, `privacy.html`, `legal.html`, `404.html`, `assets/favicon.svg`, `robots.txt`, `sitemap.xml` (21 URLs).
- Checkout: license-key box now always visible with a **Paste Key** button, `?gumroad_key=&auto_download=1` auto-verification, and an **All-Access Vault** (12 one-click downloads).

## 2. Inventory (audited)

| dataset | rows | size | R2 | HF | quality | preview |
|---|---|---|---|---|---|---|
| `chart-plot-visual-qa-core` | 1,000 | 13.8 MB | OK | OK | OK | OK |
| `botanical-agricultural-leaf-vision` | 994 | 40.4 MB | OK | OK | OK | OK |
| `web-ui-grounding-core` | 704 | 24.2 MB | OK | OK | OK | OK |
| `traffic-road-sign-urban-vision` | 500 | 65.2 MB | OK | OK | OK | OK |
| `cookie-consent-modal-traps` | 400 | 3.3 MB | OK | OK | OK | OK |
| `open-document-layout-tables` | 400 | 30.8 MB | OK | OK | OK | OK |
| `retail-shelf-packaging-ocr` | 400 | 40.0 MB | OK | OK | OK | OK |
| `invoice-receipt-document-parsing` | 400 | 9.0 MB | OK | OK | OK | OK |
| `architectural-floorplan-blueprint-cv` | 350 | 25.8 MB | OK | OK | OK | OK |
| `enterprise-saas-form-flows` | 332 | 11.6 MB | OK | OK | OK | OK |
| `devtools-terminal-ide-grounding` | 310 | 12.3 MB | OK | OK | OK | OK |
| `mobile-app-screen-icon-grounding` | 275 | 10.2 MB | OK | OK | OK | OK |

**Audit:** `audit_all_datasets.py` → 12 datasets, **0 failures** (`AUDIT_REPORT.json`).

## 3. Infra & QA scoreboard

| Check | Result |
|---|---|
| R2 objects byte-matched (`datto-datasets`) | 12/12 OK + bundle OK |
| Hugging Face sample HTTP 200 | 12/12 |
| `QUALITY_REPORT.json` pass (nulls, dupes, 0–1000 bbox, image bytes) | 12/12 |
| `tests/test_v4_suite.mjs` | **22/22 pass** |
| Live crawl desktop 1440×900 + mobile 390×844 | **42 page loads, 0 failures** |
| Live console errors / uncaught exceptions | 0 |
| Live HTTP ≥400 on pages | 0 |
| Mobile horizontal overflow | 0 px on all pages |
| API smoke `POST /api/download` bad slug | 404 (expected) |
| API smoke `GET /api/check-solana-ref` invalid ref | 400 (expected) |

Report files: `datto-factory/AUDIT_REPORT.json`, `datto-factory/QA_LIVE_REPORT.json`.

## 4. Honest limitations (do not paper over)

1. **Three photography packs have no bounding boxes** (`retail-shelf-packaging-ocr`, `architectural-floorplan-blueprint-cv`, `traffic-road-sign-urban-vision`) because Wikimedia Commons ships no region ground truth. They carry `region_annotations: none` in `meta_json` and label/category metadata only. Same for the leaf pack (`botanical-agricultural-leaf-vision`): classification labels, no boxes.
2. **Volume shortfalls vs brief:** `enterprise-saas-form-flows` 332/400 screens, `devtools-terminal-ide-grounding` 310/350, `mobile-app-screen-icon-grounding` 275/350. Cause: only pages with ≥3 qualifying controls are kept (no padding with duplicate screenshots). Raising them needs more seed domains, not fabricated rows.
3. **Gumroad product ids** exist only for pack #1; the other 11 fall back to the Solana rail until ids are created (`GUMROAD_PRODUCTS_TO_CREATE.md`).
4. **GitHub push blocked** — PAT lacks `Contents: write` (`ACTION_REQUIRED_ON_RETURN.md`).
5. Nothing claims audit/certification/benchmark results; `QUALITY_REPORT.json` lists the checks actually executed.

## 5. Pipeline (reproducible)

```
datto-factory/
  cv_factory.py                # init → harvest → clean → enrich → package → quality → r2 → hf → web
  sync_catalog.py              # data/datasets.json from live state (no hardcoded numbers)
  build_static_pages.py        # docs/terms/privacy/legal/404 + favicon + robots + sitemap
  build_launch_kit.py          # marketing/LAUNCH_KIT_V4.md from live state
  audit_all_datasets.py        # parquet + R2 + HF + quality + preview
  qa_live.py                   # live desktop/mobile crawl + API smoke
  _lib/{cvlib,uiharvest,htmlrender,commons}.py
  products/<NNN>-<slug>/{config.json,harvest.py,quality_check? ,state.json,dist/}
```

Deploy used: `npx wrangler@4 pages deploy . --project-name=datto-warehouse --branch=main`.

## 6. Next actions

1. Add `Contents: write` to the GitHub PAT → `git push -u origin main`.
2. Create the 11 Gumroad products + All-Access → set `GUMROAD_PRODUCT_ID_00N` secrets.
3. Optional: extend seeds for 005/006/011 to reach the volume targets.
4. Optional: turn the four no-bbox packs into proper detection sets by adding a licensed annotation source.
