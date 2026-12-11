"""Single source of truth for the `datto` developer CLI.

No third-party imports, no side effects: every network value can be overridden
with an environment variable, so the same package works against production, a
preview deployment, or a local mock server in tests.
"""

from __future__ import annotations

import os

__version__ = "0.1.0"

# --------------------------------------------------------------------- network
DEFAULT_BASE_URL = "https://datto-warehouse.pages.dev"
ENV_BASE_URL = "DATTO_BASE_URL"

# 8 MB is the contract shared with the factory: downloads, hashes and uploads
# are streamed in chunks of this size, so no code path ever materialises a
# whole pack in memory or on disk.
CHUNK_SIZE = 8 * 1024 * 1024
HTTP_TIMEOUT = 60
USER_AGENT = f"datto-data/{__version__} (+https://datto-warehouse.pages.dev)"

# Retries are deliberately conservative: only transient statuses are retried.
# A 4xx (bad grant, unknown slug) must fail immediately and never loop.
MAX_RETRIES = int(os.environ.get("DATTO_MAX_RETRIES", "2"))
BACKOFF_BASE = float(os.environ.get("DATTO_BACKOFF_BASE", "0.75"))
RETRY_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})

# ------------------------------------------------------------------- contracts
SLUG_PATTERN = r"[a-z0-9][a-z0-9-]{0,63}"
MAX_JSON_BYTES = 2 * 1024 * 1024

# Exit codes are a public contract (README + tests). Do not renumber.
EXIT_OK = 0        # success
EXIT_FAIL = 1      # validation failed / integrity mismatch
EXIT_DOWNLOAD = 2  # not found, HTTP/payment/network error
EXIT_DEP = 3       # missing optional dependency (pyarrow)

# ------------------------------------------------------------------ environment
ENV_GRANT = "DATTO_GRANT_ID"

# ---------------------------------------------------------------- taxonomy
# Digital AI = screens, documents, code, charts, diagrams.
# Physical AI = cameras, shelves, roads, gauges, aerial/satellite imagery.
# Used by `datto list --domain`; an explicit "domain" field on a catalog row
# always wins, so future packs can declare it without a CLI release.
DOMAIN_BY_SLUG = {
    "web-ui-grounding-core": "digital",
    "cookie-consent-modal-traps": "digital",
    "enterprise-saas-form-flows": "digital",
    "devtools-terminal-ide-grounding": "digital",
    "open-document-layout-tables": "digital",
    "botanical-agricultural-leaf-vision": "physical",
    "chart-plot-visual-qa-core": "digital",
    "retail-shelf-packaging-ocr": "physical",
    "mobile-app-screen-icon-grounding": "digital",
    "invoice-receipt-document-parsing": "digital",
    "architectural-floorplan-blueprint-cv": "digital",
    "traffic-road-sign-urban-vision": "physical",
    "code-diff-syntax-highlighting-vision": "digital",
    "medical-lab-prescription-document-ocr": "digital",
    "industrial-gauge-meter-telemetry-cv": "physical",
    "scientific-diagram-flowchart-parsing": "digital",
    "satellite-aerial-landuse-urban-grid": "physical",
    "025-industrial-panel-gauge-reading": "physical",
    "026-pcb-hardware-defect-grounding": "physical",
    "027-egocentric-affordance-keyframes": "physical",
    "028-retail-shelf-logistics-dense": "physical",
}

_PHYSICAL_HINTS = (
    "leaf", "plant", "botanical", "shelf", "retail", "road-sign", "traffic",
    "gauge", "meter", "telemetry", "industrial", "satellite", "aerial",
    "landuse", "sensor", "robot",
)


def infer_domain(slug: str, task_type: str = "") -> str:
    """Classify a pack as digital or physical without extra metadata."""
    if slug in DOMAIN_BY_SLUG:
        return DOMAIN_BY_SLUG[slug]
    haystack = f"{slug} {task_type}".lower()
    return "physical" if any(h in haystack for h in _PHYSICAL_HINTS) else "digital"
