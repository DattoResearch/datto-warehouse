/**
 * Canonical product catalog - the ONLY price source for every payment rail.
 * GENERATED from data/datasets.json by datto-factory/generate_catalog_module.py
 * Never trust a price sent by the client.
 */

export const ALL_ACCESS_SLUG = 'all-access-pass';
export const ALL_ACCESS_ALIASES = Object.freeze({ 'all-access-vault': 'all-access-pass' });

export const DATASETS = Object.freeze({
  "020-modal-obstruction-recovery": { priceUsd: 39, title: "Modal Obstruction & Recovery (Cookie / Dialog / Popup)", rows: 900, annotations: 2259, vertical: "digital-agents", status: "live", bundle: false },
  "021-form-validation-error-states": { priceUsd: 49, title: "Form Validation Error States (Inline Errors & Disabled Submit)", rows: 1102, annotations: 4408, vertical: "digital-agents", status: "live", bundle: false },
  "022-cli-error-fix-traces": { priceUsd: 49, title: "CLI Error → Fix Traces (Verified Exit Codes)", rows: 1560, annotations: 0, vertical: "code-cli", status: "live", bundle: false },
  "023-gui-element-attributes": { priceUsd: 59, title: "GUI Element Attributes (Role, ARIA, Text & Coordinates)", rows: 1200, annotations: 4800, vertical: "digital-agents", status: "live", bundle: false },
  "024-table-to-json-exact": { priceUsd: 59, title: "Table to JSON Exact (Cells, Text & Coordinates)", rows: 1000, annotations: 29200, vertical: "document-ai", status: "live", bundle: false },
  "025-industrial-panel-gauge-reading": { priceUsd: 69, title: "Industrial Panel & Gauge Reading", rows: 1464, annotations: 4259, vertical: "physical-ai", status: "live", bundle: false },
  "026-pcb-hardware-defect-grounding": { priceUsd: 69, title: "PCB Hardware Defect Grounding", rows: 1200, annotations: 5300, vertical: "physical-ai", status: "live", bundle: false },
  "027-egocentric-affordance-keyframes": { priceUsd: 79, title: "Egocentric Affordance Keyframes", rows: 1200, annotations: 1788, vertical: "physical-ai", status: "live", bundle: false },
  "028-retail-shelf-logistics-dense": { priceUsd: 69, title: "Retail Shelf & Logistics Dense Detection", rows: 1200, annotations: 72000, vertical: "physical-ai", status: "live", bundle: false },
  "architectural-floorplan-blueprint-cv": { priceUsd: 79, title: "Architectural Floorplans & Blueprints (CC0/CC-BY)", rows: 257, annotations: 0, vertical: "document-ai", status: "live", bundle: false },
  "botanical-agricultural-leaf-vision": { priceUsd: 49, title: "Botanical & Agricultural Leaf Vision (CC0/CC-BY)", rows: 738, annotations: 0, vertical: "physical-ai", status: "live", bundle: false },
  "chart-plot-visual-qa-core": { priceUsd: 59, title: "Chart & Plot Visual QA Core (Grounded Tables)", rows: 10000, annotations: 33335, vertical: "document-ai", status: "live", bundle: false },
  "code-diff-syntax-highlighting-vision": { priceUsd: 79, title: "Code Diff & Syntax Highlighting Vision", rows: 4500, annotations: 141030, vertical: "code-cli", status: "live", bundle: false },
  "cookie-consent-modal-traps": { priceUsd: 39, title: "Cookie Consent & Modal Dismissal Traps", rows: 576, annotations: 2304, vertical: "digital-agents", status: "live", bundle: false },
  "devtools-terminal-ide-grounding": { priceUsd: 79, title: "DevTools, Terminal & IDE Grounding (Multi-Viewport)", rows: 1503, annotations: 41888, vertical: "code-cli", status: "live", bundle: false },
  "enterprise-saas-form-flows": { priceUsd: 89, title: "Enterprise SaaS Form Flows (Multi-Viewport)", rows: 1502, annotations: 12598, vertical: "digital-agents", status: "live", bundle: false },
  "industrial-gauge-meter-telemetry-cv": { priceUsd: 69, title: "Industrial Gauges & Meter Telemetry (CC0/CC-BY)", rows: 2369, annotations: 0, vertical: "physical-ai", status: "live", bundle: false },
  "invoice-receipt-document-parsing": { priceUsd: 69, title: "Invoice & Receipt Document Parsing (Grounded JSON)", rows: 6000, annotations: 42000, vertical: "document-ai", status: "live", bundle: false },
  "medical-lab-prescription-document-ocr": { priceUsd: 89, title: "Medical Lab & Prescription Document OCR (Synthetic, Non-PII)", rows: 4020, annotations: 67850, vertical: "document-ai", status: "live", bundle: false },
  "mobile-app-screen-icon-grounding": { priceUsd: 59, title: "Mobile App Screen & Icon Grounding (390x844)", rows: 1503, annotations: 15651, vertical: "digital-agents", status: "live", bundle: false },
  "open-document-layout-tables": { priceUsd: 69, title: "Open Document Layout & Tables (Public Domain)", rows: 6038, annotations: 72164, vertical: "document-ai", status: "live", bundle: false },
  "retail-shelf-packaging-ocr": { priceUsd: 69, title: "Retail Shelf & Packaging Imagery (OCR-ready, CC0/CC-BY)", rows: 299, annotations: 0, vertical: "physical-ai", status: "live", bundle: false },
  "satellite-aerial-landuse-urban-grid": { priceUsd: 79, title: "Satellite & Aerial Land-Use Imagery (CC0/CC-BY)", rows: 1897, annotations: 0, vertical: "physical-ai", status: "live", bundle: false },
  "scientific-diagram-flowchart-parsing": { priceUsd: 79, title: "Scientific Diagrams & Flowchart Parsing", rows: 5040, annotations: 47040, vertical: "document-ai", status: "live", bundle: false },
  "traffic-road-sign-urban-vision": { priceUsd: 69, title: "Traffic Signs & Urban Street Scenes (CC0/CC-BY)", rows: 330, annotations: 0, vertical: "physical-ai", status: "live", bundle: false },
  "web-ui-grounding-core": { priceUsd: 79, title: "Web UI Grounding Core (Desktop & Mobile)", rows: 1203, annotations: 33946, vertical: "digital-agents", status: "live", bundle: false },
  "all-access-pass": { priceUsd: 199, title: "All-Access Warehouse Pass (All 26 Datasets)", rows: 0, annotations: 0, vertical: 'all', status: 'live', bundle: true, all_access: true, included_slugs: ["020-modal-obstruction-recovery", "021-form-validation-error-states", "022-cli-error-fix-traces", "023-gui-element-attributes", "024-table-to-json-exact", "025-industrial-panel-gauge-reading", "026-pcb-hardware-defect-grounding", "027-egocentric-affordance-keyframes", "028-retail-shelf-logistics-dense", "architectural-floorplan-blueprint-cv", "botanical-agricultural-leaf-vision", "chart-plot-visual-qa-core", "code-diff-syntax-highlighting-vision", "cookie-consent-modal-traps", "devtools-terminal-ide-grounding", "enterprise-saas-form-flows", "industrial-gauge-meter-telemetry-cv", "invoice-receipt-document-parsing", "medical-lab-prescription-document-ocr", "mobile-app-screen-icon-grounding", "open-document-layout-tables", "retail-shelf-packaging-ocr", "satellite-aerial-landuse-urban-grid", "scientific-diagram-flowchart-parsing", "traffic-road-sign-urban-vision", "web-ui-grounding-core"] },
});

export const BUNDLES = Object.freeze({
  "bundle-digital-agents": { priceUsd: 129, title: "Digital Agents & Code CLI Bundle", rows: 0, annotations: 0, vertical: "digital-agents", verticals: ["digital-agents", "code-cli"], status: "live", bundle: true, included_slugs: ["020-modal-obstruction-recovery", "021-form-validation-error-states", "022-cli-error-fix-traces", "023-gui-element-attributes", "code-diff-syntax-highlighting-vision", "cookie-consent-modal-traps", "devtools-terminal-ide-grounding", "enterprise-saas-form-flows", "mobile-app-screen-icon-grounding", "web-ui-grounding-core"] },
  "bundle-physical-ai": { priceUsd: 129, title: "Physical AI & Industrial Bundle", rows: 0, annotations: 0, vertical: "physical-ai", verticals: ["physical-ai"], status: "live", bundle: true, included_slugs: ["025-industrial-panel-gauge-reading", "026-pcb-hardware-defect-grounding", "027-egocentric-affordance-keyframes", "028-retail-shelf-logistics-dense", "botanical-agricultural-leaf-vision", "industrial-gauge-meter-telemetry-cv", "retail-shelf-packaging-ocr", "satellite-aerial-landuse-urban-grid", "traffic-road-sign-urban-vision"] },
  "bundle-document-ai": { priceUsd: 119, title: "Document AI & Table Extraction Bundle", rows: 0, annotations: 0, vertical: "document-ai", verticals: ["document-ai"], status: "live", bundle: true, included_slugs: ["024-table-to-json-exact", "architectural-floorplan-blueprint-cv", "chart-plot-visual-qa-core", "invoice-receipt-document-parsing", "medical-lab-prescription-document-ocr", "open-document-layout-tables", "scientific-diagram-flowchart-parsing"] },
});

export const SOLANA_MINTS = Object.freeze({
  USDT: 'Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB',
  USDC: 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
});

export const SOLANA_DECIMALS = 6;

export function sanitizeSlug(rawSlug) {
  return String(rawSlug || '').replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 80);
}

export function canonicalSlug(rawSlug) {
  const slug = sanitizeSlug(rawSlug);
  return ALL_ACCESS_ALIASES[slug] || slug;
}

export function getProduct(rawSlug) {
  const slug = canonicalSlug(rawSlug);
  if (!slug) return null;
  if (Object.prototype.hasOwnProperty.call(DATASETS, slug)) return { slug, ...DATASETS[slug] };
  if (Object.prototype.hasOwnProperty.call(BUNDLES, slug)) return { slug, ...BUNDLES[slug] };
  return null;
}

export function isBundle(productOrSlug) {
  const product = typeof productOrSlug === 'string' ? getProduct(productOrSlug) : productOrSlug;
  return Boolean(product && (product.bundle === true || product.all_access === true));
}

export function includedSlugs(productOrSlug) {
  const product = typeof productOrSlug === 'string' ? getProduct(productOrSlug) : productOrSlug;
  if (!product) return [];
  if (Array.isArray(product.included_slugs) && product.included_slugs.length) return product.included_slugs.slice();
  return [product.slug];
}

export function isPurchasable(productOrSlug) {
  const product = typeof productOrSlug === 'string' ? getProduct(productOrSlug) : productOrSlug;
  return Boolean(product && String(product.status || 'live') === 'live');
}

export function allDatasetSlugs() {
  return Object.keys(DATASETS).filter((s) => {
    const p = DATASETS[s];
    return s !== ALL_ACCESS_SLUG && p.bundle !== true && p.status !== 'coming_soon';
  });
}

export function allBundleSlugs() {
  return [ALL_ACCESS_SLUG, ...Object.keys(BUNDLES)].filter((s) => getProduct(s) && isPurchasable(s));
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
