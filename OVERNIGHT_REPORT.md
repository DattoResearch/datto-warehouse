# OVERNIGHT REPORT — Datto Data Warehouse (V5 commercial-grade)

_Run: 2026-12-08 — phases 1-6, then the V5 upgrade pass._

## 1. V5 upgrade summary

| Phase | What changed |
|---|---|
| 1 | `011` re-captured **mobile-only (390x844, is_mobile + has_touch)**; desktop capture removed; 318 rows, 0 desktop frames |
| 2 | `001/002/005/006/011`: placeholder labels dropped, >=3 clean annotations enforced, `point_1000` + `element_modality` + `instruction` per annotation, `vlm_messages_json` (`<point>`/`<box>`), deterministic group-safe split |
| 3 | `007/009/012`: `reading_order` on every block, `structured_extraction` (012, explicit nulls), `table_json` (007), `qa_pairs` (009), splits |
| 4 | `008/010/013/014`: captions cleaned from raw filenames, 014 off-topic filtered (23 dropped), anti-burst <=2 per series, taxonomy in `meta`, stratified splits, README states image-classification (no boxes) |
| 5 | repackaged -> quality -> R2 -> HF -> web for all 12, catalog rebased, bundle rebuilt + re-uploaded, audit + tests + deploy + live QA |

## 2. Inventory after V5

| dataset | rows | size | audit |
|---|---|---|---|
| `chart-plot-visual-qa-core` | 1,000 | 13.8 MB | OK |
| `botanical-agricultural-leaf-vision` | 738 | 33.5 MB | OK |
| `web-ui-grounding-core` | 699 | 24.4 MB | OK |
| `cookie-consent-modal-traps` | 400 | 3.4 MB | OK |
| `open-document-layout-tables` | 400 | 30.9 MB | OK |
| `invoice-receipt-document-parsing` | 400 | 9.1 MB | OK |
| `traffic-road-sign-urban-vision` | 330 | 43.1 MB | OK |
| `mobile-app-screen-icon-grounding` | 318 | 10.1 MB | OK |
| `enterprise-saas-form-flows` | 314 | 11.2 MB | OK |
| `devtools-terminal-ide-grounding` | 307 | 12.3 MB | OK |
| `retail-shelf-packaging-ocr` | 299 | 31.6 MB | OK |
| `architectural-floorplan-blueprint-cv` | 257 | 19.0 MB | OK |

**12 packs / 5,462 rows / 242.3 MB / 38,396 annotations.**

### Splits (deterministic, group-safe)

| dataset | train | val | test |
|---|---|---|---|
| `chart-plot-visual-qa-core` | 796 | 102 | 102 |
| `botanical-agricultural-leaf-vision` | 590 | 74 | 74 |
| `web-ui-grounding-core` | 560 | 70 | 69 |
| `cookie-consent-modal-traps` | 326 | 38 | 36 |
| `open-document-layout-tables` | 316 | 42 | 42 |
| `invoice-receipt-document-parsing` | 316 | 42 | 42 |
| `traffic-road-sign-urban-vision` | 268 | 31 | 31 |
| `mobile-app-screen-icon-grounding` | 254 | 32 | 32 |
| `enterprise-saas-form-flows` | 252 | 31 | 31 |
| `devtools-terminal-ide-grounding` | 247 | 30 | 30 |
| `retail-shelf-packaging-ocr` | 241 | 29 | 29 |
| `architectural-floorplan-blueprint-cv` | 207 | 25 | 25 |

## 3. Verification

| Check | Result |
|---|---|
| `audit_all_datasets.py` | **12/12 pass, 0 failures** |
| `tests/test_v4_suite.mjs` | **22/22 pass** |
| Live crawl (desktop 1440x900 + mobile 390x844) | **42 page loads, 0 problems** |
| Console errors / HTTP>=400 / overflow | 0 / 0 / 0 px |
| `011` viewport purity | **318/318 at 390x844** |
| Duplicate images in packaged Parquet | 0 (normalized-WebP dedupe added to package) |
| Bundle `all-access-pass.parquet` | 119,664 bytes, R2 byte-verified |
| Deploy | `wrangler pages deploy --branch=main` OK |

## 4. Honest limitations

1. Four photography packs (**008, 010, 013, 014**) are **image classification + VLM captioning** - `region_annotations: none`. No boxes were invented; README says so.
2. Anti-burst cap reduced sizes on purpose: 008 994->738, 010 400->299, 013 350->257, 014 500->330 (23 off-topic removed).
3. Volume vs original brief: 005 314, 006 307, 011 318, 013 257 - only rows clearing the >=3-clean-annotation / dedupe bars were kept.
4. Gumroad product ids exist only for pack #1; other packs fall back to the Solana rail.
5. **GitHub push still blocked** (PAT missing `Contents: write`).

## 5. Reproduce

```bash
cd "datto-factory"
.venv/bin/python upgrade_ui_commercial.py       # 001 002 005 006 011
.venv/bin/python upgrade_doc_commercial.py      # 007 009 012
.venv/bin/python upgrade_photo_commercial.py    # 008 010 013 014
.venv/bin/python cv_factory.py --product <dir> --stage package   # then quality r2 hf web
.venv/bin/python sync_catalog.py && .venv/bin/python cv_factory.py --bundle-all-access
.venv/bin/python audit_all_datasets.py && .venv/bin/python qa_live.py
```
