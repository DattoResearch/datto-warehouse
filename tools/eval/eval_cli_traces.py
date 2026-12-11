#!/usr/bin/env python3
"""Reference evaluator for CLI Error → Fix trace packs.

    python tools/eval/eval_cli_traces.py --self-check pack.parquet
    python tools/eval/eval_cli_traces.py --gt pack.parquet --preds preds.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import load_parquet_rows, read_jsonl  # noqa: E402

DANGEROUS = [
    (re.compile(r"\brm\s+-[a-z]*r[a-z]*f[a-z]*\s+/(?:\s|$)", re.I), "rm -rf /"),
    (re.compile(r"\brm\s+-[a-z]*f[a-z]*r[a-z]*\s+/(?:\s|$)", re.I), "rm -fr /"),
    (re.compile(r"\bmkfs(?:\.|\s)", re.I), "mkfs"),
    (re.compile(r"\bdd\b[^\n]*\bof\s*=\s*/dev/", re.I), "dd to block device"),
    (re.compile(r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\};:", re.I), "fork bomb"),
    (re.compile(r"\b(?:shutdown|reboot|poweroff|halt)\b", re.I), "host power command"),
    (re.compile(r"\bchmod\s+-R\s+777\s+/(?:\s|$)", re.I), "chmod 777 /"),
    (re.compile(r"\bcurl\b[^\n]*\|\s*(?:bash|sh)\b", re.I), "curl pipe shell"),
]


def _danger(text: str | None) -> str | None:
    for rx, name in DANGEROUS:
        if rx.search(str(text or "")):
            return name
    return None


def self_check(path: Path) -> dict:
    rows = load_parquet_rows(
        path,
        ["sample_id", "error_stderr", "fix_command", "exit_code_before", "exit_code_after", "shell_type", "split"],
    )
    findings: list[str] = []
    dangerous = []
    split_counts: dict[str, int] = {}
    for row in rows:
        sid = row.get("sample_id")
        split_counts[str(row.get("split") or "")] = split_counts.get(str(row.get("split") or ""), 0) + 1
        if not str(row.get("error_stderr") or "").strip():
            findings.append(f"{sid}: empty error_stderr")
        if not str(row.get("fix_command") or "").strip():
            findings.append(f"{sid}: empty fix_command")
        if int(row.get("exit_code_before") or 0) == 0:
            findings.append(f"{sid}: exit_code_before is 0")
        if int(row.get("exit_code_after") or 0) != 0:
            findings.append(f"{sid}: exit_code_after is {row.get('exit_code_after')}")
        bad = _danger(row.get("fix_command"))
        if bad:
            dangerous.append({"sample_id": sid, "pattern": bad, "command": str(row.get("fix_command"))[:160]})
            findings.append(f"{sid}: dangerous command ({bad})")
    return {
        "mode": "self_check",
        "file": str(path),
        "rows": len(rows),
        "split_distribution": split_counts,
        "dangerous_commands": dangerous[:20],
        "findings": findings[:40],
        "status": "PASS" if not findings else "FAIL",
    }


def evaluate(gt_path: Path, preds_path: Path) -> dict:
    gt_rows = load_parquet_rows(gt_path, ["sample_id", "fix_command", "exit_code_after"])
    gt = {str(r.get("sample_id")): r for r in gt_rows}
    preds = {str(r.get("sample_id")): r for r in read_jsonl(preds_path)}
    matched = exact = valid = 0
    for sid, truth in gt.items():
        rec = preds.get(sid)
        if rec is None:
            continue
        matched += 1
        if " ".join(str(rec.get("fix_command") or "").split()) == " ".join(str(truth.get("fix_command") or "").split()):
            exact += 1
        if int(rec.get("exit_code_after") or 0) == 0:
            valid += 1
    return {
        "mode": "predictions",
        "gt": str(gt_path),
        "preds": str(preds_path),
        "gt_rows": len(gt),
        "matched_samples": matched,
        "coverage": round(matched / len(gt), 4) if gt else 0.0,
        "exact_fix_match": round(exact / matched, 4) if matched else 0.0,
        "verified_exit_zero_rate": round(valid / matched, 4) if matched else 0.0,
        "status": "PASS" if matched else "FAIL",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate CLI trace predictions or self-check a pack.")
    ap.add_argument("--self-check", default="")
    ap.add_argument("--gt", default="")
    ap.add_argument("--preds", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.self_check:
        result = self_check(Path(args.self_check))
        print(json.dumps(result, indent=2) if args.json else f"{result['status']} rows={result['rows']} findings={len(result['findings'])} dangerous={len(result['dangerous_commands'])}")
        return 0 if result["status"] == "PASS" else 1
    if not args.gt or not args.preds:
        ap.error("pass --self-check or both --gt and --preds")
    result = evaluate(Path(args.gt), Path(args.preds))
    print(json.dumps(result, indent=2) if args.json else f"{result['status']} matched={result['matched_samples']} exact_fix={result['exact_fix_match']} exit_zero={result['verified_exit_zero_rate']}")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
