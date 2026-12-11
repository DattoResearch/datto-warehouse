/**
 * Canonical product catalog - the ONLY price source for every payment rail.
 * GENERATED from data/datasets.json by datto-factory/generate_catalog_module.py
 * Never trust a price sent by the client.
 */

export const ALL_ACCESS_SLUG = 'all-access-pass';

export const DATASETS = Object.freeze({
  "020-modal-obstruction-recovery": { priceUsd: 39, title: "Modal Obstruction & Recovery (Cookie / Dialog / Popup)", rows: 900, annotations: 2259 },
  "021-form-validation-error-states": { priceUsd: 49, title: "Form Validation Error States (Inline Errors & Disabled Submit)", rows: 1102, annotations: 4408 },
  "022-cli-error-fix-traces": { priceUsd: 49, title: "CLI Error → Fix Traces (Verified Exit Codes)", rows: 1560, annotations: 0 },
  "023-gui-element-attributes": { priceUsd: 59, title: "GUI Element Attributes (Role, ARIA, Text & Coordinates)", rows: 1200, annotations: 4800 },
  "024-table-to-json-exact": { priceUsd: 59, title: "Table to JSON Exact (Cells, Text & Coordinates)", rows: 1000, annotations: 29200 },
  "025-industrial-panel-gauge-reading": { priceUsd: 69, title: "Industrial Panel & Gauge Reading", rows: 1464, annotations: 4259 },
  "026-pcb-hardware-defect-grounding": { priceUsd: 69, title: "PCB Hardware Defect Grounding", rows: 1200, annotations: 5300 },
  "027-egocentric-affordance-keyframes": { priceUsd: 79, title: "Egocentric Affordance Keyframes", rows: 1200, annotations: 1788 },
  "028-retail-shelf-logistics-dense": { priceUsd: 69, title: "Retail Shelf & Logistics Dense Detection", rows: 1200, annotations: 72000 },
  "architectural-floorplan-blueprint-cv": { priceUsd: 79, title: "Architectural Floorplans & Blueprints (CC0/CC-BY)", rows: 257, annotations: 0 },
  "botanical-agricultural-leaf-vision": { priceUsd: 49, title: "Botanical & Agricultural Leaf Vision (CC0/CC-BY)", rows: 738, annotations: 0 },
  "chart-plot-visual-qa-core": { priceUsd: 59, title: "Chart & Plot Visual QA Core (Grounded Tables)", rows: 10000, annotations: 33335 },
  "code-diff-syntax-highlighting-vision": { priceUsd: 79, title: "Code Diff & Syntax Highlighting Vision", rows: 4500, annotations: 141030 },
  "cookie-consent-modal-traps": { priceUsd: 39, title: "Cookie Consent & Modal Dismissal Traps", rows: 576, annotations: 2304 },
  "devtools-terminal-ide-grounding": { priceUsd: 79, title: "DevTools, Terminal & IDE Grounding (Multi-Viewport)", rows: 1503, annotations: 41888 },
  "enterprise-saas-form-flows": { priceUsd: 89, title: "Enterprise SaaS Form Flows (Multi-Viewport)", rows: 1502, annotations: 12598 },
  "industrial-gauge-meter-telemetry-cv": { priceUsd: 69, title: "Industrial Gauges & Meter Telemetry (CC0/CC-BY)", rows: 2369, annotations: 0 },
  "invoice-receipt-document-parsing": { priceUsd: 69, title: "Invoice & Receipt Document Parsing (Grounded JSON)", rows: 6000, annotations: 42000 },
  "medical-lab-prescription-document-ocr": { priceUsd: 89, title: "Medical Lab & Prescription Document OCR (Synthetic, Non-PII)", rows: 4020, annotations: 67850 },
  "mobile-app-screen-icon-grounding": { priceUsd: 59, title: "Mobile App Screen & Icon Grounding (390x844)", rows: 1503, annotations: 15651 },
  "open-document-layout-tables": { priceUsd: 69, title: "Open Document Layout & Tables (Public Domain)", rows: 6038, annotations: 72164 },
  "retail-shelf-packaging-ocr": { priceUsd: 69, title: "Retail Shelf & Packaging Imagery (OCR-ready, CC0/CC-BY)", rows: 299, annotations: 0 },
  "satellite-aerial-landuse-urban-grid": { priceUsd: 79, title: "Satellite & Aerial Land-Use Imagery (CC0/CC-BY)", rows: 1897, annotations: 0 },
  "scientific-diagram-flowchart-parsing": { priceUsd: 79, title: "Scientific Diagrams & Flowchart Parsing", rows: 5040, annotations: 47040 },
  "traffic-road-sign-urban-vision": { priceUsd: 69, title: "Traffic Signs & Urban Street Scenes (CC0/CC-BY)", rows: 330, annotations: 0 },
  "web-ui-grounding-core": { priceUsd: 79, title: "Web UI Grounding Core (Desktop & Mobile)", rows: 1203, annotations: 33946 },
  "all-access-pass": { priceUsd: 199, title: "All-Access Pass - 26 Datasets", rows: 0, annotations: 0 },
});

export const SOLANA_MINTS = Object.freeze({
  USDT: 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',
  USDC: 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
});

export const SOLANA_DECIMALS = 6;

export function sanitizeSlug(rawSlug) {
  return String(rawSlug || '').replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 80);
}

export function getProduct(rawSlug) {
  const slug = sanitizeSlug(rawSlug);
  if (!slug || !Object.prototype.hasOwnProperty.call(DATASETS, slug)) return null;
  return { slug, ...DATASETS[slug] };
}

export function allDatasetSlugs() {
  return Object.keys(DATASETS).filter((s) => s !== ALL_ACCESS_SLUG);
}

export function priceCents(product) {
  return Math.round(Number(product.priceUsd) * 100);
}

export function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' },
  });
}
