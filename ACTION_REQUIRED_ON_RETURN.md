# ACTION REQUIRED ON RETURN

_Session: autonomous CV marathon, 2026-12-08 (Hermes / Cashflow2). Everything below is either blocked on a credential or a decision only you can make._

## 1. GitHub push — blocked (needs `Contents: write`)
- **Symptom:** `git push` → `403 Resource not accessible by personal access token`; the PAT in `datto-factory/.env` (`GITHUB_TOKEN`, user `DattoResearch`) has repo admin but **no `Contents: write`** scope, so both git push and the contents API are refused.
- **Fix:** create a fine-grained PAT for `DattoResearch/datto-warehouse` with **Contents: Read and write** (+ Metadata: Read), drop it into `datto-factory/.env` as `GITHUB_TOKEN`, then:
  ```bash
  cd "/home/reganda-ro-valdora/Project Cashflow 2/Web Design/datto-warehouse" && git push -u origin main
  ```
- Local `main` is committed and clean; no `.env`, `*.parquet` or `IMPORTANT.txt` staged (checked).

## 2. Gumroad product ids for the other 11 packs
See `GUMROAD_PRODUCTS_TO_CREATE.md`. Only `web-ui-grounding-core` has a product id today; every other pack falls back to the Solana rail (0% processor fee) and shows the storefront link.

## 3. Deliberate non-actions (no fabricated data)
- No bounding boxes invented for the photography packs (retail packaging, floorplans, traffic signs, leaves). They ship `region_annotations: none`.
- No "audited / guaranteed / benchmark" claims anywhere. `QUALITY_REPORT.json` lists the checks actually run.

## 4. Final inventory (audited 2026-12-08)

| dataset | rows | size | audit |
|---|---|---|---|
| `chart-plot-visual-qa-core` | 1,000 | 13.8 MB | OK |
| `botanical-agricultural-leaf-vision` | 994 | 40.4 MB | OK |
| `web-ui-grounding-core` | 704 | 24.2 MB | OK |
| `traffic-road-sign-urban-vision` | 500 | 65.2 MB | OK |
| `cookie-consent-modal-traps` | 400 | 3.3 MB | OK |
| `open-document-layout-tables` | 400 | 30.8 MB | OK |
| `retail-shelf-packaging-ocr` | 400 | 40.0 MB | OK |
| `invoice-receipt-document-parsing` | 400 | 9.0 MB | OK |
| `architectural-floorplan-blueprint-cv` | 350 | 25.8 MB | OK |
| `enterprise-saas-form-flows` | 332 | 11.6 MB | OK |
| `devtools-terminal-ide-grounding` | 310 | 12.3 MB | OK |
| `mobile-app-screen-icon-grounding` | 275 | 10.2 MB | OK |

- Audit: **0 failures** across 12 packs (parquet, R2 byte match, HF HTTP 200, quality, preview).
- Live QA: **42 page loads**, 0 console errors, 0 404s, 0 px mobile overflow; API smoke 404/400 as expected.
- Reports: `../datto-factory/AUDIT_REPORT.json`, `../datto-factory/QA_LIVE_REPORT.json`, `OVERNIGHT_REPORT.md`.
