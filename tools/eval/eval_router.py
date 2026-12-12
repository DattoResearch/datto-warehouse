"""Single buyer entrypoint routing any Datto pack slug to its reference evaluator."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent

PACK_ROUTING: dict[str, dict[str, str]] = {
    # Phase 2 digital mini-packs (020-024)
    "020-modal-obstruction-recovery": {"evaluator": "eval_grounding.py", "family": "gui_grounding_v2"},
    "021-form-validation-error-states": {"evaluator": "eval_grounding.py", "family": "gui_grounding_v2"},
    "022-cli-error-fix-traces": {"evaluator": "eval_cli_traces.py", "family": "cli_trace_fix"},
    "023-gui-element-attributes": {"evaluator": "eval_grounding.py", "family": "gui_grounding_v2"},
    "024-table-to-json-exact": {"evaluator": "eval_document_table.py", "family": "document_table_v1"},
    # Phase 3 physical AI packs (025-028)
    "025-industrial-panel-gauge-reading": {"evaluator": "eval_physical_vision.py", "family": "physical_vision_v1"},
    "026-pcb-hardware-defect-grounding": {"evaluator": "eval_physical_vision.py", "family": "physical_vision_v1"},
    "027-egocentric-affordance-keyframes": {"evaluator": "eval_physical_vision.py", "family": "physical_vision_v1"},
    "028-retail-shelf-logistics-dense": {"evaluator": "eval_physical_vision.py", "family": "physical_vision_v1"},
    # Core grounding & structured packs (001-018)
    "web-ui-grounding-core": {"evaluator": "eval_grounding.py", "family": "gui_grounding"},
    "cookie-consent-modal-traps": {"evaluator": "eval_grounding.py", "family": "gui_grounding"},
    "enterprise-saas-form-flows": {"evaluator": "eval_grounding.py", "family": "gui_grounding"},
    "devtools-terminal-ide-grounding": {"evaluator": "eval_grounding.py", "family": "gui_grounding"},
    "open-document-layout-tables": {"evaluator": "eval_grounding.py", "family": "document_grounding"},
    "chart-plot-visual-qa-core": {"evaluator": "eval_grounding.py", "family": "chart_qa"},
    "mobile-app-screen-icon-grounding": {"evaluator": "eval_grounding.py", "family": "gui_grounding"},
    "invoice-receipt-document-parsing": {"evaluator": "eval_grounding.py", "family": "document_grounding"},
    "code-diff-syntax-highlighting-vision": {"evaluator": "eval_grounding.py", "family": "code_grounding"},
    "medical-lab-prescription-document-ocr": {"evaluator": "eval_grounding.py", "family": "document_grounding"},
    "scientific-diagram-flowchart-parsing": {"evaluator": "eval_grounding.py", "family": "diagram_grounding"},
    # Photography / classification packs (region_annotations: none)
    "botanical-agricultural-leaf-vision": {"evaluator": "classification_only", "family": "photo_classification"},
    "retail-shelf-packaging-ocr": {"evaluator": "classification_only", "family": "photo_classification"},
    "architectural-floorplan-blueprint-cv": {"evaluator": "classification_only", "family": "photo_classification"},
    "traffic-road-sign-urban-vision": {"evaluator": "classification_only", "family": "photo_classification"},
    "industrial-gauge-meter-telemetry-cv": {"evaluator": "classification_only", "family": "photo_classification"},
    "satellite-aerial-landuse-urban-grid": {"evaluator": "classification_only", "family": "photo_classification"},
}
def resolve_route(slug: str) -> dict[str, str] | None:
    return PACK_ROUTING.get(slug.strip().lower())
def main() -> None:
    ap = argparse.ArgumentParser(description="Route any Datto pack to its reference evaluator.")
    ap.add_argument("--slug", help="Dataset slug (e.g. 025-industrial-panel-gauge-reading)")
    ap.add_argument("--list", action="store_true", help="List all supported slugs and evaluators")
    ap.add_argument("--self-check", help="Parquet path for self-check")
    ap.add_argument("--gt", help="Ground-truth Parquet path")
    ap.add_argument("--preds", help="Predictions JSONL path")
    ap.add_argument("--json", action="store_true", help="Pass --json to evaluator")
    args = ap.parse_args()

    if args.list:
        print(json.dumps(PACK_ROUTING, indent=2) if args.json else "\n".join(f"{k}: {v['evaluator']} ({v['family']})" for k, v in sorted(PACK_ROUTING.items())))
        sys.exit(0)

    if not args.slug:
        ap.error("--slug is required (or pass --list)")

    route = resolve_route(args.slug)
    if not route:
        print(json.dumps({"error": "unknown_slug", "slug": args.slug}), file=sys.stderr)
        sys.exit(1)

    if route["evaluator"] == "classification_only":
        msg = {
            "slug": args.slug,
            "family": route["family"],
            "region_annotations": "none",
            "note": "Photography/classification pack without bounding boxes; evaluate caption/class accuracy against caption + vlm_messages_json.",
        }
        print(json.dumps(msg, indent=2))
        sys.exit(0)

    script = EVAL_DIR / route["evaluator"]
    cmd = [sys.executable, str(script)]
    if args.self_check:
        cmd += ["--self-check", args.self_check]
    elif args.gt and args.preds:
        cmd += ["--gt", args.gt, "--preds", args.preds]
    else:
        ap.error("Provide --self-check <pack.parquet> or both --gt and --preds")
    if args.json:
        cmd.append("--json")

    proc = subprocess.run(cmd)
    sys.exit(proc.returncode)
if __name__ == "__main__":
    main()
