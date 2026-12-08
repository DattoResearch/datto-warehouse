# ACTION REQUIRED ON RETURN

_Session: Datto CV marathon + V5 commercial upgrade, 2026-12-08 (Hermes / Cashflow2)._

## 1. GitHub push - blocked (needs `Contents: write`)
- **Symptom:** `git push` -> `403 Resource not accessible by personal access token`. The PAT in `datto-factory/.env` (`GITHUB_TOKEN`, user `DattoResearch`) has repo admin but no `Contents: write`, so git push and the contents API are both refused.
- **Fix:** create a fine-grained PAT for `DattoResearch/datto-warehouse` with **Contents: Read and write** (+ Metadata: Read), put it in `datto-factory/.env` as `GITHUB_TOKEN`, then:
  ```bash
  cd "/home/reganda-ro-valdora/Project Cashflow 2/Web Design/datto-warehouse" && git push -u origin main
  ```

## 2. Gumroad product ids (11 packs + All-Access)
See `GUMROAD_PRODUCTS_TO_CREATE.md`. Only `web-ui-grounding-core` has a product id; other packs fall back to the Solana rail.

## 3. Deliberate non-actions
- No bounding boxes invented for photography packs (008/010/013/014): they ship `region_annotations: none`.
- No "audited / guaranteed / benchmark" claims; `QUALITY_REPORT.json` lists only checks actually run.
- Anti-burst dedupe reduced photography pack sizes on purpose (<=2 photos per series).

## 4. Final inventory after V5 (audited)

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

- Audit: **12/12 pass, 0 failures** (parquet, R2 byte match, HF 200, quality, preview).
- Tests: **22/22** (`tests/test_v4_suite.mjs`).
- Live QA: **42 page loads**, 0 console errors, 0 404s, 0 px mobile overflow.
- `011` confirmed **318/318 frames at 390x844** (mobile-only).
- Bundle: `all-access-pass.parquet` 119,664 bytes, R2 byte-verified.
- Reports: `OVERNIGHT_REPORT.md`, `../datto-factory/AUDIT_REPORT.json`, `../datto-factory/QA_LIVE_REPORT.json`.
