# Datto Data Warehouse — Changelog

Every pack carries a `revision` (`YYYY-Www`) that matches `<slug>.manifest.json` in the
`datto-datasets` R2 bucket. A defect fix re-issues the pack with a **new SHA-256** and a new
revision line here — that is what _Full Remediation_ means in practice.

## 2026-W50 — companion files + preview rows (2026-12-11)

Added buyer-facing companions to every shipped pack, next to the Parquet in R2:
`manifest.json` (rows, splits, SHA-256, revision, schema), `checksums.json`, `README_SCHEMA.md`,
`load_sample.py`, and `preview_rows.json` (20 real rows, no login required).

| pack | rows | annotations | size | sha256 |
|---|---|---|---|---|
| `020-modal-obstruction-recovery` | 900 | 2,259 | 25.9 MB | `55790d5a77b9aff7…` |
| `021-form-validation-error-states` | 1,102 | 4,408 | 39.2 MB | `be0a1f6a70de8c2c…` |
| `022-cli-error-fix-traces` | 1,560 | 0 | 36.5 MB | `1466f24ec740ca6e…` |
| `023-gui-element-attributes` | 1,200 | 4,800 | 40.8 MB | `e651dd7b4286ff56…` |
| `024-table-to-json-exact` | 1,000 | 29,200 | 42.7 MB | `7dd62891f071f299…` |
| `025-industrial-panel-gauge-reading` | 1,464 | 4,259 | 151.1 MB | `3aba7fe8aea52f1c…` |
| `026-pcb-hardware-defect-grounding` | 1,200 | 5,300 | 108.9 MB | `5fa4cb47132a75f3…` |
| `027-egocentric-affordance-keyframes` | 1,200 | 1,788 | 82.4 MB | `79849901d7db45fd…` |
| `028-retail-shelf-logistics-dense` | 1,200 | 72,000 | 208.2 MB | `961c2efd7ae58806…` |
| `architectural-floorplan-blueprint-cv` | 257 | 0 | 19.0 MB | `591c308d9cc19766…` |
| `botanical-agricultural-leaf-vision` | 738 | 0 | 33.5 MB | `d7f189fa23886dfe…` |
| `chart-plot-visual-qa-core` | 10,000 | 33,335 | 133.8 MB | `38721f82c0bde137…` |
| `code-diff-syntax-highlighting-vision` | 4,500 | 141,030 | 87.2 MB | `95e0bbf9c562a4b4…` |
| `cookie-consent-modal-traps` | 576 | 2,304 | 4.8 MB | `34e53e7ce1fa6e33…` |
| `devtools-terminal-ide-grounding` | 1,503 | 41,888 | 76.9 MB | `79a72a6919f3d242…` |
| `enterprise-saas-form-flows` | 1,502 | 12,598 | 57.5 MB | `b8fe67092db84322…` |
| `industrial-gauge-meter-telemetry-cv` | 2,369 | 0 | 265.3 MB | `c1c47e374ca5554e…` |
| `invoice-receipt-document-parsing` | 6,000 | 42,000 | 206.3 MB | `91736a8e87c7a6b6…` |
| `medical-lab-prescription-document-ocr` | 4,020 | 67,850 | 89.0 MB | `62eb1f84e1cd1ae6…` |
| `mobile-app-screen-icon-grounding` | 1,503 | 15,651 | 55.3 MB | `cffe3a400e9889b7…` |
| `open-document-layout-tables` | 6,038 | 72,164 | 562.6 MB | `9b5a045de69e124b…` |
| `retail-shelf-packaging-ocr` | 299 | 0 | 31.6 MB | `c0381f3a3a458b2c…` |
| `satellite-aerial-landuse-urban-grid` | 1,897 | 0 | 278.2 MB | `c3fd55d7d32e7569…` |
| `scientific-diagram-flowchart-parsing` | 5,040 | 47,040 | 77.4 MB | `7f2b2f54ff8aa422…` |
| `traffic-road-sign-urban-vision` | 330 | 0 | 43.1 MB | `f496545e1dff8a88…` |
| `web-ui-grounding-core` | 1,203 | 33,946 | 53.8 MB | `d36b60356ca9a471…` |

Verify any pack: `sha256sum <slug>.parquet` must equal `checksums.json → files[0].sha256`.
