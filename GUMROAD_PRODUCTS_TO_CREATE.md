# GUMROAD PRODUCTS TO CREATE (11 remaining packs + All-Access Pass)

Only `web-ui-grounding-core` is wired today (product_id `ZjwRWrAXgu53d_R9nBPn3g==`, URL `https://dattoresearch.gumroad.com/l/nxzllq`).
Create the rest as **Digital product → License key** so `/api/download` can verify them, then set the ids as Pages secrets
(`GUMROAD_PRODUCT_ID_00N`, `GUMROAD_ALL_ACCESS_PRODUCT_ID`) — no code change needed.

| Product name | Price (USD) | Suggested Gumroad slug | Env secret | Dataset slug |
|---|---|---|---|---|
| Cookie Consent & Modal Dismissal Traps | $39 | `cookie-consent-modal-traps` | `GUMROAD_PRODUCT_ID_002` | `cookie-consent-modal-traps` |
| Verified MCP Servers & Tool Schemas | $59 | `verified-mcp-tool-schemas` | `` | `verified-mcp-tool-schemas` |
| Spot Margin Volatility & Trade Signal Trajectories | $69 | `spot-margin-volatility-trajectories` | `` | `spot-margin-volatility-trajectories` |
| Enterprise SaaS Form Flows (Multi-Viewport) | $89 | `enterprise-saas-form-flows` | `GUMROAD_PRODUCT_ID_005` | `enterprise-saas-form-flows` |
| DevTools, Terminal & IDE Grounding (Multi-Viewport) | $79 | `devtools-terminal-ide-grounding` | `GUMROAD_PRODUCT_ID_006` | `devtools-terminal-ide-grounding` |
| Open Document Layout & Tables (Public Domain) | $69 | `open-document-layout-tables` | `GUMROAD_PRODUCT_ID_007` | `open-document-layout-tables` |
| Botanical & Agricultural Leaf Vision (CC0/CC-BY) | $49 | `botanical-agricultural-leaf-vision` | `GUMROAD_PRODUCT_ID_008` | `botanical-agricultural-leaf-vision` |
| Chart & Plot Visual QA Core (Grounded Tables) | $59 | `chart-plot-visual-qa-core` | `GUMROAD_PRODUCT_ID_009` | `chart-plot-visual-qa-core` |
| Retail Shelf & Packaging Imagery (OCR-ready, CC0/CC-BY) | $69 | `retail-shelf-packaging-ocr` | `GUMROAD_PRODUCT_ID_010` | `retail-shelf-packaging-ocr` |
| Mobile App Screen & Icon Grounding (390x844) | $59 | `mobile-app-screen-icon-grounding` | `GUMROAD_PRODUCT_ID_011` | `mobile-app-screen-icon-grounding` |
| Invoice & Receipt Document Parsing (Grounded JSON) | $69 | `invoice-receipt-document-parsing` | `GUMROAD_PRODUCT_ID_012` | `invoice-receipt-document-parsing` |
| Architectural Floorplans & Blueprints (CC0/CC-BY) | $79 | `architectural-floorplan-blueprint-cv` | `GUMROAD_PRODUCT_ID_013` | `architectural-floorplan-blueprint-cv` |
| Traffic Signs & Urban Street Scenes (CC0/CC-BY) | $69 | `traffic-road-sign-urban-vision` | `GUMROAD_PRODUCT_ID_014` | `traffic-road-sign-urban-vision` |

**License-key settings:** enable license keys, unlimited uses per buyer with a 10-download cap enforced server-side; receipt custom message:
`Your download is instant — go to https://datto-warehouse.pages.dev/checkout.html?slug=<slug> and paste this license key.`

**All-Access Pass ($199):** same product type; its key unlocks every slug via `/api/download` (`all_access` KV flag).

Until a product id exists, the checkout page routes that pack to the Solana rail (0% processor fee) and shows the storefront link instead of a broken buy button.
