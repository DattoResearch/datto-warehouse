#!/usr/bin/env python3
"""Pack 022 — cli-error-fix-traces.

Every pair is executed in an isolated temporary directory: the failing command
must return non-zero, the fix command must return 0. The terminal image is a
render of that real transcript, and the text columns carry the exact commands
and exit codes.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import make_record  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

SLUG = "022-cli-error-fix-traces"
TITLE = "CLI Error → Fix Traces (Verified Exit Codes)"
PRICE = 49
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
CATEGORIES = [
    "bash_missing_file",
    "bash_permission",
    "mkdir_existing",
    "rm_missing",
    "python_missing_module",
    "python_syntax",
    "node_missing_module",
    "git_invalid_flag",
    "shell_command_not_found",
]
CAT_SPLIT = {name: ("train" if i < 7 else ("val" if i == 7 else "test")) for i, name in enumerate(CATEGORIES)}


def _run(cwd: str, command: str, timeout: int = 10) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            command,
            shell=True,
            executable="/bin/bash",
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "GIT_TERMINAL_PROMPT": "0"},
        )
        output = (proc.stderr or "") + (proc.stdout or "")
        return proc.returncode, output.strip()
    except subprocess.TimeoutExpired:
        return 124, "command timed out"
    except Exception as exc:
        return 125, f"{type(exc).__name__}: {exc}"


def _terminal_png(shell: str, before: str, error: str, fix: str, code_before: int, index: int) -> bytes:
    width, height = 960, 480
    bg = (10, 13, 19)
    panel = (18, 23, 34)
    fg = (226, 232, 240)
    muted = (139, 148, 168)
    bad = (248, 113, 113)
    good = (74, 222, 128)
    accent = [(109, 140, 255), (45, 212, 191), (245, 158, 11), (244, 114, 182), (167, 139, 250)][index % 5]
    im = Image.new("RGB", (width, height), bg)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, width - 10, height - 10), radius=14, fill=panel, outline=(40, 48, 66), width=1)
    d.rectangle((10, 10, width - 10, 48), fill=(24, 30, 44))
    for i, color in enumerate([(239, 68, 68), (245, 158, 11), (34, 197, 94)]):
        d.ellipse((26 + i * 20, 24, 38 + i * 20, 36), fill=color)
    d.text((100, 22), f"{shell} — isolated trace #{index:04d}", font=ImageFont.truetype(FONT, 15), fill=muted)
    d.rectangle((10, 48, 16, height - 10), fill=accent)
    font = ImageFont.truetype(FONT, 16)
    small = ImageFont.truetype(FONT, 14)
    y = 68
    d.text((32, y), "$ " + before, font=font, fill=fg)
    y += 26
    for line in textwrap.wrap(error.replace("\t", "  ") or "(no output)", width=94)[:10]:
        d.text((32, y), line, font=small, fill=bad)
        y += 20
    y += 8
    d.text((32, y), f"exit code: {code_before}", font=small, fill=bad)
    y += 30
    d.text((32, y), "$ " + fix, font=font, fill=good)
    y += 26
    d.text((32, y), "exit code: 0  ·  fixed", font=small, fill=good)
    d.text((width - 250, height - 36), "Datto CLI trace · executed, not invented", font=small, fill=muted)
    import io

    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def build_variants() -> list[dict]:
    variants: list[dict] = []
    # 400 missing-file variants
    for i in range(400):
        name = f"notes_{i:04d}.txt"
        variants.append({
            "category": "bash_missing_file", "shell": "bash",
            "setup": "", "before": f"cat {name}", "fix": f"touch {name} && cat {name}",
        })
    # 300 permission variants
    for i in range(300):
        name = f"secret_{i:04d}.txt"
        variants.append({
            "category": "bash_permission", "shell": "bash",
            "setup": f"printf 'hello\\n' > {name} && chmod 000 {name}",
            "before": f"cat {name}", "fix": f"chmod 644 {name} && cat {name}",
        })
    # 200 mkdir variants
    for i in range(200):
        name = f"reports_{i:04d}"
        variants.append({
            "category": "mkdir_existing", "shell": "bash",
            "setup": f"mkdir {name}", "before": f"mkdir {name}", "fix": f"mkdir -p {name}",
        })
    # 200 rm variants
    for i in range(200):
        name = f"cache_{i:04d}.tmp"
        variants.append({
            "category": "rm_missing", "shell": "bash",
            "setup": "", "before": f"rm {name}", "fix": f"rm -f {name}",
        })
    # 200 python missing module
    for i in range(200):
        name = f"mod_{i:04d}"
        variants.append({
            "category": "python_missing_module", "shell": "python",
            "setup": "", "before": f"python3 -c 'import {name}'", "fix": f"touch {name}.py && python3 -c 'import {name}'",
        })
    # 100 python syntax
    for i in range(100):
        name = f"broken_{i:04d}.py"
        variants.append({
            "category": "python_syntax", "shell": "python",
            "setup": f"printf 'print(\\n' > {name}", "before": f"python3 {name}",
            "fix": f"printf 'print(\"ok\")\\n' > {name} && python3 {name}",
        })
    # 100 node missing module
    for i in range(100):
        name = f"mod_{i:04d}.js"
        variants.append({
            "category": "node_missing_module", "shell": "node",
            "setup": "", "before": f"node -e \"require('./{name}')\"",
            "fix": f"printf 'module.exports = 1\\n' > {name} && node -e \"require('./{name}')\"",
        })
    # 30 git invalid flag (valid repo)
    for i in range(30):
        variants.append({
            "category": "git_invalid_flag", "shell": "git",
            "setup": "git init -q",
            "before": "git --definitely-not-a-real-flag",
            "fix": "git status",
        })
    # 30 shell command not found
    for i in range(30):
        name = f"tool_{i:04d}"
        variants.append({
            "category": "shell_command_not_found", "shell": "bash",
            "setup": "",
            "before": f"{name}",
            "fix": f"printf '#!/bin/sh\\nexit 0\\n' > {name} && chmod +x {name} && PATH=\"$PWD:$PATH\" {name}",
        })
    return variants


def generate(limit: int = 0) -> list[dict]:
    records: list[dict] = []
    variants = build_variants()
    if limit:
        variants = variants[:limit]
    for index, v in enumerate(variants):
        with tempfile.TemporaryDirectory(prefix="datto_cli_") as tmp:
            if v["setup"]:
                setup_code, setup_out = _run(tmp, v["setup"])
                if setup_code != 0:
                    continue
            before_code, before_out = _run(tmp, v["before"])
            if before_code == 0:
                continue
            fix_code, fix_out = _run(tmp, v["fix"])
            if fix_code != 0:
                continue
            if v["category"] == "bash_permission" and before_code == 0:
                continue
            error = before_out[:900] or f"exit status {before_code}"
            png = _terminal_png(v["shell"], v["before"], error, v["fix"], before_code, index)
            records.append(
                make_record(
                    slug=SLUG,
                    png=png,
                    caption=f"{v['category']}: `{v['before']}` → exit {before_code}",
                    task="Diagnose the failing command, apply the exact fix, and verify exit code 0",
                    anns=[],
                    source_url=f"https://datto.local/cli-trace/{v['category']}/{index:05d}",
                    split_key=f"cli:{index:05d}",
                    viewport={"name": "960x480", "width": 960, "height": 480, "is_mobile": False},
                    kind="cli",
                    license="Datto-Original-Capture",
                    attribution="Datto CLI trace, executed in an isolated temporary directory",
                    profile_fields={
                        "shell_type": v["shell"],
                        "error_stderr": error[:1200],
                        "fix_command": v["fix"][:800],
                        "exit_code_before": int(before_code),
                        "exit_code_after": int(fix_code),
                    },
                    meta={
                        "category": v["category"],
                        "command": v["before"],
                        "fix_output": fix_out[:400],
                        "exit_code_before": before_code,
                        "exit_code_after": fix_code,
                        "isolated_cwd": True,
                    },
                    vlm=[
                        {"role": "user", "content": f"This command failed:\n{v['before']}\n\n{error[:500]}\n\nWhat is the fix?"},
                        {"role": "assistant", "content": v["fix"]},
                    ],
                    sample_id=f"{SLUG}_{v['category']}_{index:05d}",
                )
            )
        if limit and len(records) >= limit:
            break
    return records


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    records = generate(args.limit)
    summary = {
        "slug": SLUG,
        "rows": len(records),
        "categories": {c: sum(1 for r in records if r["meta"]["category"] == c) for c in CATEGORIES},
        "verified_before_nonzero": all(r["exit_code_before"] != 0 for r in records),
        "verified_after_zero": all(r["exit_code_after"] == 0 for r in records),
    }
    print(json.dumps(summary, indent=2) if args.json else summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
