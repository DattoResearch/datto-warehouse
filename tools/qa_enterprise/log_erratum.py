#!/usr/bin/env python3
"""Record a dataset erratum in data/erratum.json and regenerate ERRATUM_LOG.md."""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

STATUSES = ("OPEN", "PATCHED", "VERIFIED")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def render_markdown(data: dict) -> str:
    lines = [
        "# Datto Erratum & Remediation Log",
        "",
        "Every buyer-reported anomaly is recorded here with its investigation status and the",
        "revision + SHA-256 of the fix. Machine-readable source: `data/erratum.json`.",
        "",
        f"_Last updated: {data.get('updated_at', '')}_",
        "",
        "| ID | Reported | Pack | Revision | Status | Summary | SHA-256 after fix |",
        "|---|---|---|---|---|---|---|",
    ]
    for e in data.get("entries") or []:
        lines.append(
            f"| {e.get('id','')} | {e.get('reported_at','')} | `{e.get('slug','')}` | "
            f"{e.get('revision','') or '—'} | **{e.get('status','')}** | "
            f"{str(e.get('summary','')).replace('|','/')[:160]} | "
            f"{('`' + e.get('sha256_after','')[:16] + '…`') if e.get('sha256_after') else '—'} |"
        )
    if not data.get("entries"):
        lines.append("| — | — | — | — | — | No erratum recorded | — |")
    lines += [
        "",
        "## Protocol",
        "",
        "- **OPEN** — report received; reproduction and scope under investigation.",
        "- **PATCHED** — a corrected pack revision has been built and uploaded.",
        "- **VERIFIED** — buyer-facing checksum/manifest re-verified; close the ticket.",
        "- Never edit a historical row. Add a new entry or update the same ID with a new revision.",
        "",
    ]
    return "\n".join(lines)


def write(root: Path, data: dict) -> None:
    data["updated_at"] = _now()
    (root / "data").mkdir(parents=True, exist_ok=True)
    (root / "data" / "erratum.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (root / "ERRATUM_LOG.md").write_text(render_markdown(data), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Append/update a Datto erratum.")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--id", default="")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--revision", default="")
    ap.add_argument("--sha256", default="")
    ap.add_argument("--status", choices=STATUSES, default="OPEN")
    ap.add_argument("--summary", required=True)
    ap.add_argument("--details", default="")
    ap.add_argument("--reported-by", default="buyer")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.revision and not re.fullmatch(r"\d{4}-W\d{2}", args.revision):
        ap.error("--revision must look like 2026-W50")
    if args.sha256 and not re.fullmatch(r"[0-9a-fA-F]{64}", args.sha256):
        ap.error("--sha256 must be 64 hex characters")
    root = Path(args.root)
    path = root / "data" / "erratum.json"
    data = {"schema_version": "1.0", "updated_at": _now(), "entries": []}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    entries = data.setdefault("entries", [])
    now = _now()
    target = next((e for e in entries if args.id and e.get("id") == args.id), None)
    if target is None:
        target = {
            "id": args.id or f"ERR-{len(entries) + 1:04d}",
            "reported_at": now,
            "reported_by": args.reported_by,
            "slug": args.slug,
            "revision": args.revision,
            "sha256_after": args.sha256,
            "status": args.status,
            "summary": args.summary,
            "details": args.details,
            "updated_at": now,
        }
        entries.append(target)
    else:
        target.update(
            {
                "slug": args.slug,
                "revision": args.revision or target.get("revision", ""),
                "sha256_after": args.sha256 or target.get("sha256_after", ""),
                "status": args.status,
                "summary": args.summary,
                "details": args.details or target.get("details", ""),
                "updated_at": now,
            }
        )
    write(root, data)
    if args.json:
        print(json.dumps(target, indent=2))
    else:
        print(f"{target['id']} {target['status']} {target['slug']} -> {root / 'ERRATUM_LOG.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
