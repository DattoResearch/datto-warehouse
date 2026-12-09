# OVERNIGHT REPORT — Datto Data Warehouse (V5-scale, 17 packs)

## 1. Final inventory (17 packs, 34,452 rows, 1761.3 MB)

| dataset | rows | size | audit |
|---|---|---|---|
| `open-document-layout-tables` | 6,038 | 562.6 MB | OK |
| `invoice-receipt-document-parsing` | 6,000 | 206.3 MB | OK |
| `scientific-diagram-flowchart-parsing` | 5,040 | 77.4 MB | OK |
| `code-diff-syntax-highlighting-vision` | 4,500 | 87.2 MB | OK |
| `medical-lab-prescription-document-ocr` | 4,020 | 89.3 MB | OK |
| `industrial-gauge-meter-telemetry-cv` | 2,295 | 258.0 MB | OK |
| `satellite-aerial-landuse-urban-grid` | 1,897 | 278.2 MB | OK |
| `chart-plot-visual-qa-core` | 1,000 | 13.8 MB | OK |
| `botanical-agricultural-leaf-vision` | 738 | 33.5 MB | OK |
| `web-ui-grounding-core` | 699 | 24.4 MB | OK |
| `cookie-consent-modal-traps` | 400 | 3.4 MB | OK |
| `traffic-road-sign-urban-vision` | 330 | 43.1 MB | OK |
| `mobile-app-screen-icon-grounding` | 318 | 10.1 MB | OK |
| `enterprise-saas-form-flows` | 314 | 11.2 MB | OK |
| `devtools-terminal-ide-grounding` | 307 | 12.3 MB | OK |
| `retail-shelf-packaging-ocr` | 299 | 31.6 MB | OK |
| `architectural-floorplan-blueprint-cv` | 257 | 19.0 MB | OK |

Catalog annotations: **400,897** · verified: **17/17**

## 2. New packs 015–019 (this round)

| pack | target | delivered |
|---|---|---|
| 015 code-diff-syntax-highlighting-vision | 4,500 | **4,500** (141,030 annotations) |
| 016 medical-lab-prescription-document-ocr | 4,000 | **4,020** (67,850 annotations, synthetic non-PII) |
| 017 industrial-gauge-meter-telemetry-cv | 3,500 | 2,295 (Commons supply + anti-burst cap) |
| 018 scientific-diagram-flowchart-parsing | 5,000 | **5,040** (47,040 node boxes) |
| 019 satellite-aerial-landuse-urban-grid | 4,000 | 1,897 (Commons supply + anti-burst cap) |

Also scaled in the same pass: **007 → 6,038** rows / 72,164 annotations, **012 → 6,000** rows / 42,000 annotations.

## 3. Zero-disk architecture (verified)

- `_lib/stream_packer.py`: in-memory WebP (q82 photos / q88 UI-text) → Parquet row groups of 100 in `/tmp` → multipart R2 upload → `head_object` byte compare → HF sample/README/audit/quality → `rmtree` in `finally`.
- `cleanup_local_artifacts.py` freed **1.77 GB** after verifying 12/12 R2 objects; project disk holds no raw images or Parquet.
- `audit_zero_disk.py` audits R2 + HF + quality + catalog + previews with **no local Parquet**.
- `build_bundle_stream.py` builds the All-Access bundle from HF samples inside `/tmp` (425 rows / 17 datasets / 206,695 B, R2 byte-verified, temp removed).

## 4. Verification

| Check | Result |
|---|---|
| `audit_zero_disk.py` | **17/17 pass, 0 failures** |
| `tests/test_v4_suite.mjs` | **22/22 pass** |
| Live QA (desktop 1440x900 + mobile 390x844) | **52 page loads, 0 problems**, 0 console errors, 0 overflow |
| API smoke | 404 bad slug / 400 invalid ref (as expected) |
| Deploy | `wrangler pages deploy --branch=main` OK |
| Bundle | 425 rows, byte-verified, `/tmp` cleaned |

## 5. Known gaps (honest)

1. **Split skew**: packs produced via `StreamPacker` (015/016/018, and 017/019) report `train`-only splits — the per-window `assign_splits` needs proportional allocation when a window is smaller than 2,000 rows. Data is still unique; only the split column is wrong.
2. **Volume shortfalls**: 017 2,295/3,500 and 019 1,897/4,000 — Commons supply after off-topic filter, dhash dedupe and the <=2-per-series cap.
3. **009 chart pack still 1,000 rows** (the 10k job was stopped to free CPU); rerun `run_scale.py --dataset charts --target 10000` alone.
4. **GUI packs 001/002/005/006/011 remain at 699/400/314/307/318** — no streaming GUI capture generator yet.
5. **GitHub push still blocked** (PAT lacks `Contents: write`); commits are local only.
