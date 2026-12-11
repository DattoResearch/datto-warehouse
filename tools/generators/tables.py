#!/usr/bin/env python3
"""Pack 024 — table-to-json-exact.

Each row is a rendered table whose ground truth is the DOM itself: every cell
carries its row, column, exact text and 0-1000 box in `table_cells_json`.
No OCR is involved, so there is nothing to hallucinate.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (  # noqa: E402
    THEMES,
    VIEWPORTS,
    Renderer,
    annotation,
    assign_group_splits,
    esc,
    html_doc,
    make_record,
    pick_theme,
)

SLUG = "024-table-to-json-exact"
TITLE = "Table to JSON Exact (Cells, Text & Coordinates)"
PRICE = 59
THEME_SPLIT = {t["name"]: ("train" if i < 4 else ("val" if i == 4 else "test")) for i, t in enumerate(THEMES)}

TABLE_TYPES = [
    ("financial statement", ["Line item", "FY2024", "FY2025", "Change"]),
    ("invoice line items", ["Description", "Qty", "Unit price", "Amount"]),
    ("product catalog", ["SKU", "Product", "Category", "Price", "Stock"]),
    ("technical specification", ["Parameter", "Min", "Typical", "Max", "Unit"]),
    ("payroll register", ["Employee", "Role", "Gross", "Tax", "Net"]),
    ("inventory snapshot", ["Warehouse", "SKU", "On hand", "Reserved", "Available"]),
    ("pricing matrix", ["Plan", "Seats", "Monthly", "Annual", "Support"]),
    ("expense report", ["Date", "Merchant", "Category", "Amount"]),
    ("KPI summary", ["Metric", "Target", "Actual", "Variance"]),
    ("shipping manifest", ["Tracking", "Destination", "Weight", "Status"]),
]

VENDORS = ["Acme Supply", "Northwind Trading", "Globex", "Initech", "Umbrella", "Soylent", "Hooli", "Vandelay"]
PRODUCTS = ["Desk lamp", "Canvas bag", "Coffee grinder", "Headphones", "Notebook", "Keyboard", "Planter", "Smart bulb"]
CATEGORIES = ["Lighting", "Bags", "Kitchen", "Audio", "Paper", "Input", "Decor", "Smart home"]


def cell_text(table_type: str, r: int, c: int, rng: random.Random) -> str:
    kind = table_type.split()[0]
    if c == 0:
        if "invoice" in table_type:
            return f"{rng.choice(PRODUCTS)} #{rng.randint(100, 999)}"
        if "payroll" in table_type:
            return rng.choice(["A. Putri", "B. Santoso", "C. Wijaya", "D. Lestari", "E. Pratama", "F. Hidayat"])
        if "inventory" in table_type:
            return rng.choice(["JKT-01", "SBY-02", "BDG-03", "MKS-04"])
        if "shipping" in table_type:
            return f"1Z{rng.randint(10**9, 10**10 - 1)}"
        if "pricing" in table_type:
            return rng.choice(["Starter", "Growth", "Scale", "Enterprise"])
        if "expense" in table_type:
            return f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
        if "KPI" in table_type:
            return rng.choice(["Activation", "Retention", "NRR", "CAC payback", "Gross margin"])
        if "technical" in table_type:
            return rng.choice(["Voltage", "Current", "Temp", "Pressure", "Flow"])
        return rng.choice(["Revenue", "COGS", "Gross profit", "Opex", "EBITDA", "Net income"])
    if c == 1:
        if "invoice" in table_type:
            return str(rng.randint(1, 40))
        if "pricing" in table_type:
            return str(rng.choice([5, 10, 25, 50]))
        if "technical" in table_type:
            return f"{rng.uniform(0.1, 9.9):.2f}"
        if "payroll" in table_type or "KPI" in table_type:
            return f"{rng.randint(10, 99)}%"
        return f"${rng.randint(1000, 90000):,}"
    if c == 2:
        if "invoice" in table_type:
            return f"${rng.uniform(2, 480):,.2f}"
        if "pricing" in table_type:
            return f"${rng.randint(9, 199)}"
        if "technical" in table_type:
            return f"{rng.uniform(1, 12):.2f}"
        if "KPI" in table_type:
            return f"{rng.randint(60, 120)}%"
        if "shipping" in table_type:
            return f"{rng.uniform(0.2, 24):.1f} kg"
        return f"${rng.randint(1000, 90000):,}"
    if c == 3:
        if "invoice" in table_type:
            qty = rng.randint(1, 9)
            return f"${qty * rng.uniform(2, 80):,.2f}"
        if "technical" in table_type:
            return rng.choice(["V", "A", "°C", "bar", "L/min"])
        if "KPI" in table_type:
            return f"{rng.randint(-12, 18):+d}%"
        if "shipping" in table_type:
            return rng.choice(["In transit", "Delivered", "Delayed", "Returned"])
        return f"{rng.randint(-20, 40):+d}%"
    return rng.choice(["Active", "Pending", "Review", "Archived"]) if "shipping" in table_type else f"${rng.randint(100, 9000):,}"


def build_page(theme: dict, table_type: tuple, index: int, rng: random.Random) -> tuple[str, int, int]:
    name, headers = table_type
    rows = 4 + (index % 4)
    cols = len(headers)
    header_html = "".join(
        f'<th data-cell data-r="0" data-c="{c}" data-ann data-ann-label="{esc(h)} column header" data-ann-cat="cell">{esc(h)}</th>'
        for c, h in enumerate(headers)
    )
    body_rows = []
    for r in range(1, rows + 1):
        cells = []
        for c in range(cols):
            text = cell_text(name, r, c, rng)
            align = "right" if c > 0 and not any(k in name for k in ("invoice", "payroll", "shipping", "product")) else "left"
            cells.append(
                f'<td data-cell data-r="{r}" data-c="{c}" data-ann data-ann-label="{esc(text)}" data-ann-cat="cell" class="{align}">{esc(text)}</td>'
            )
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    body = f"""
<header class="top"><div class="wrap navrow"><span class="brand">Ledgerworks</span>
  <nav class="nav"><a href="#">Reports</a><a href="#">Tables</a><a href="#">Exports</a></nav>
  <button class="btn ghost" data-ann data-ann-label="Open export menu" data-ann-cat="control" role="button">Export</button>
</div></header>
<main class="wrap">
  <div class="pagehead">
    <div><span class="pill accent-soft">Document AI · exact cells</span><h1>{esc(name.title())}</h1>
    <p class="muted">Report {index + 1} · generated 2026-12-11 · currency USD unless noted</p></div>
    <div class="badge card"><strong>{rows}×{cols}</strong><span class="muted small">cells ground truth</span></div>
  </div>
  <section class="card tablewrap">
    <table><thead><tr>{header_html}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>
  </section>
  <section class="card footnote"><p class="muted small">Every cell is extracted from the DOM at render time. The JSON contract is <span class="mono">[{'{'}r,c,text,bbox_1000{'}'}]</span>; numbers are kept as displayed, not recomputed.</p></section>
</main>
"""
    css = f"""
.top{{border-bottom:1px solid var(--border)}} .navrow{{display:flex;align-items:center;justify-content:space-between;padding:15px 0}}
.pagehead{{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;margin:26px 0 16px}}
h1{{font-size:30px;letter-spacing:-.03em;margin:6px 0 4px}}
.badge{{border:1px solid var(--border);display:flex;flex-direction:column;align-items:flex-end;gap:2px;padding:12px 16px}}
.badge strong{{font-size:22px}}
.tablewrap{{border:1px solid var(--border);padding:0;overflow:hidden;margin-bottom:16px}}
table{{width:100%;border-collapse:collapse;font-size:14px}}
th{{text-align:left;font-size:12px;letter-spacing:.02em;color:var(--muted);background:color-mix(in srgb,var(--accent) 10%,transparent);padding:12px 14px;border-bottom:1px solid var(--border)}}
td{{padding:12px 14px;border-bottom:1px solid var(--border)}}
tr:last-child td{{border-bottom:0}}
tbody tr:nth-child(even){{background:color-mix(in srgb,var(--fg) 3%,transparent)}}
td.right{{text-align:right}}
.footnote{{border:1px solid var(--border);margin-bottom:40px}}
.pill{{background:var(--card);border:1px solid var(--border);border-radius:999px;padding:6px 11px;font-size:12px;font-weight:600}}
.accent-soft{{background:color-mix(in srgb,var(--accent) 18%,transparent);border-color:color-mix(in srgb,var(--accent) 35%,transparent)}}
.btn{{border:1px solid var(--border);background:var(--card);color:var(--fg);border-radius:9px;padding:9px 13px;font-weight:700}}
.btn.ghost{{background:transparent}}
@media (max-width:760px){{.wrap{{padding:16px}}h1{{font-size:24px}}.pagehead{{flex-direction:column}}table{{font-size:12px}}th,td{{padding:8px}}}}
"""
    return html_doc(f"{name} — table", body, css, theme=theme), rows + 1, cols


async def capture(limit: int = 0) -> list[dict]:
    records: list[dict] = []
    pages = limit or 1000
    async with Renderer() as renderer:
        for page_index in range(pages):
            rng = random.Random(20260500 + page_index)
            theme = pick_theme(rng)
            table_type = TABLE_TYPES[page_index % len(TABLE_TYPES)]
            vp = VIEWPORTS[page_index % 2]
            html_text, row_count, col_count = build_page(theme, table_type, page_index, rng)
            png, els = await renderer.capture(html_text, vp["name"], "[data-cell]", 80)
            cells = []
            for el in els:
                if not el.get("bbox_1000"):
                    continue
                # The extractor keeps the order of the DOM; r/c come from data attrs
                # in the browser, so reconstruct them here from the table position.
                cells.append(el)
            if not cells:
                continue
            # Re-read r/c deterministically from the DOM order: header row first.
            table_cells = []
            anns = []
            for position, el in enumerate(cells):
                r = 0 if position < col_count else 1 + (position - col_count) // col_count
                c = position % col_count
                text = (el.get("text") or el.get("label") or "").strip()
                a = annotation(el, category="cell", instruction=f"Read cell R{r}C{c}: '{text}'")
                if not a:
                    continue
                anns.append(a)
                table_cells.append({"r": r, "c": c, "text": text, "bbox_1000": a["bbox_1000"]})
            if not table_cells:
                continue
            records.append(
                make_record(
                    slug=SLUG,
                    png=png,
                    caption=f"{table_type[0]} · {row_count}×{col_count} · {vp['name']}",
                    task="Convert the table to JSON with exact cell text and 0-1000 coordinates",
                    anns=anns,
                    source_url=f"https://datto.local/table-json/{page_index:05d}",
                    split_key=f"{theme['name']}|{table_type[0]}",
                    viewport=vp,
                    kind="doc",
                    license="Datto-Original-Capture",
                    attribution="Datto original document capture, rendered locally with DOM ground truth",
                    profile_fields={
                        "table_cells_json": json.dumps(table_cells, ensure_ascii=False),
                        "row_count": row_count,
                        "col_count": col_count,
                    },
                    meta={
                        "table_type": table_type[0],
                        "table_id": f"t{page_index:05d}",
                        "cells": len(table_cells),
                        "row_count": row_count,
                        "col_count": col_count,
                        "split_group": f"t{page_index:05d}",
                    },
                    vlm=[],
                    sample_id=f"{SLUG}_{page_index:05d}",
                )
            )
            if limit and len(records) >= limit:
                return records
    assign_group_splits(records)
    return records


def generate(limit: int = 0) -> list[dict]:
    return asyncio.run(capture(limit))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    records = generate(args.limit)
    summary = {
        "slug": SLUG,
        "rows": len(records),
        "cells": sum(len(r["table_cells_json"]) if isinstance(r["table_cells_json"], list) else len(json.loads(r["table_cells_json"])) for r in records),
        "tables": len(records),
    }
    print(json.dumps(summary, indent=2) if args.json else summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
