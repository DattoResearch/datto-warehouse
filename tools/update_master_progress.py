"""Update MASTER_PROGRESS.md with the current test/verification snapshot.

Usage:
    python tools/update_master_progress.py --phase 1 --status complete
    python tools/update_master_progress.py --test "test_factory_v2.py" --passed 17 --failed 0

The file is intentionally human-readable: this script only rewrites the
"Latest verification snapshot" block so the rest of the document stays curated.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROGRESS = REPO / "MASTER_PROGRESS.md"
SNAPSHOT_START = "<!-- VERIFICATION_SNAPSHOT_START -->"
SNAPSHOT_END = "<!-- VERIFICATION_SNAPSHOT_END -->"


def git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO, text=True).strip()
    except Exception:
        return "unknown"


def render_snapshot(tests: list[dict], notes: str = "") -> str:
    lines = [
        SNAPSHOT_START,
        f"### Latest verification snapshot — {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        "",
        f"Commit: `{git_head()}`",
        "",
        "| suite | passed | failed | status |",
        "|---|---:|---:|---|",
    ]
    for item in tests:
        ok = item["failed"] == 0
        lines.append(f"| `{item['name']}` | {item['passed']} | {item['failed']} | {'PASS' if ok else 'FAIL'} |")
    if notes:
        lines += ["", notes]
    lines.append(SNAPSHOT_END)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests-json", default="", help="JSON list of {name, passed, failed}")
    ap.add_argument("--notes", default="")
    args = ap.parse_args(argv)

    if not PROGRESS.exists():
        raise SystemExit(f"missing {PROGRESS}")
    text = PROGRESS.read_text(encoding="utf-8")
    if SNAPSHOT_START not in text or SNAPSHOT_END not in text:
        raise SystemExit("snapshot markers not found in MASTER_PROGRESS.md")
    tests = json.loads(args.tests_json) if args.tests_json else []
    start = text.index(SNAPSHOT_START)
    end = text.index(SNAPSHOT_END) + len(SNAPSHOT_END)
    updated = text[:start] + render_snapshot(tests, args.notes) + text[end:]
    PROGRESS.write_text(updated, encoding="utf-8")
    print(f"updated {PROGRESS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
