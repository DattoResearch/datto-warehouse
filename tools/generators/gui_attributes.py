#!/usr/bin/env python3
"""Pack 023 — gui-element-attributes.

One page render yields several rows, each grounding one interactive element and
carrying its role, ARIA state, visible text, native-pixel box and 0-1000 box.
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

SLUG = "023-gui-element-attributes"
TITLE = "GUI Element Attributes (Role, ARIA, Text & Coordinates)"
PRICE = 59
THEME_SPLIT = {t["name"]: ("train" if i < 4 else ("val" if i == 4 else "test")) for i, t in enumerate(THEMES)}

PAGE_TYPES = [
    ("analytics dashboard", ["Overview", "Revenue", "Retention", "Experiments"]),
    ("team settings", ["Members", "Roles", "Billing", "Integrations"]),
    ("orders table", ["All orders", "Unfulfilled", "Refunds", "Archived"]),
    ("project board", ["Backlog", "In progress", "Review", "Done"]),
    ("pricing page", ["Starter", "Growth", "Scale", "Enterprise"]),
    ("customer profile", ["Profile", "Activity", "Notes", "Files"]),
    ("checkout flow", ["Cart", "Shipping", "Payment", "Review"]),
    ("search results", ["Products", "Collections", "Pages", "Articles"]),
    ("documentation", ["Guides", "API", "Examples", "Changelog"]),
    ("device console", ["Devices", "Alerts", "Firmware", "Logs"]),
]

ROLES = ["button", "link", "tab", "switch", "checkbox", "combobox", "textbox", "menuitem"]


def build_page(theme: dict, page_type: tuple, index: int, rng: random.Random) -> str:
    name, tabs = page_type
    rows = "".join(
        f"""<tr><td class="mono">#{index:04d}-{j+1}</td><td>{esc(rng.choice(['Acme', 'Northwind', 'Globex', 'Initech', 'Umbrella']))}</td>
        <td>{esc(rng.choice(['Active', 'Pending', 'Paused', 'Review']))}</td><td>${rng.randint(120, 9800):,}</td>
        <td><button class="linkbtn" data-ann data-ann-label="Open order {index:04d}-{j+1}" data-ann-cat="control" role="button">Open</button></td></tr>"""
        for j in range(4)
    )
    cards = "".join(
        f"""<article class="card metric" data-ann data-ann-label="{esc(label)} metric card" data-ann-cat="control">
        <span class="muted small">{esc(label)}</span><strong>{esc(value)}</strong><span class="delta">+{rng.randint(1, 24)}%</span></article>"""
        for label, value in [
            ("Active users", f"{rng.randint(1200, 98000):,}"),
            ("Net revenue", f"${rng.randint(12, 240)}k"),
            ("Conversion", f"{rng.uniform(1.4, 8.9):.1f}%"),
        ]
    )
    body = f"""
<header class="top"><div class="wrap navrow"><span class="brand">Northstar {esc(name.split()[0].title())}</span>
  <nav class="nav" role="navigation"><a href="#" data-ann data-ann-label="Open product navigation" data-ann-cat="control" role="link">Product</a>
  <a href="#" data-ann data-ann-label="Open pricing navigation" data-ann-cat="control" role="link">Pricing</a>
  <a href="#" data-ann data-ann-label="Open docs navigation" data-ann-cat="control" role="link">Docs</a></nav>
  <button class="btn accent" data-ann data-ann-label="Create new workspace" data-ann-cat="control" role="button" aria-expanded="false">New workspace</button>
</div></header>
<div class="wrap shell">
  <aside class="card side" role="navigation">
    <strong>Workspace</strong>
    <button class="navitem active" data-ann data-ann-label="Open {esc(tabs[0])}" data-ann-cat="control" role="tab" aria-selected="true">{esc(tabs[0])}</button>
    <button class="navitem" data-ann data-ann-label="Open {esc(tabs[1])}" data-ann-cat="control" role="tab" aria-selected="false">{esc(tabs[1])}</button>
    <button class="navitem" data-ann data-ann-label="Open {esc(tabs[2])}" data-ann-cat="control" role="tab" aria-selected="false">{esc(tabs[2])}</button>
    <button class="navitem" data-ann data-ann-label="Open {esc(tabs[3])}" data-ann-cat="control" role="tab" aria-selected="false">{esc(tabs[3])}</button>
    <label class="switch"><span class="muted small">Live updates</span><input type="checkbox" data-ann data-ann-label="Toggle live updates" data-ann-cat="control" role="switch" aria-checked="true" checked></label>
  </aside>
  <main>
    <div class="pagehead"><div><h1>{esc(name.title())}</h1><p class="muted">Showing {index + 1} of {index + 42} records · updated 2 minutes ago</p></div>
      <div class="row"><input class="input" placeholder="Search records" data-ann data-ann-label="Search records" data-ann-cat="control" role="textbox">
      <button class="btn accent" data-ann data-ann-label="Export current view" data-ann-cat="control" role="button">Export</button></div></div>
    <section class="grid three">{cards}</section>
    <section class="card tablecard"><div class="tablehead"><h2>Recent {esc(tabs[0].lower())}</h2>
      <select class="input select" data-ann data-ann-label="Filter by status" data-ann-cat="control" role="combobox" aria-expanded="false"><option>All statuses</option><option>Active</option></select></div>
      <table><thead><tr><th>ID</th><th>Account</th><th>Status</th><th>Amount</th><th></th></tr></thead><tbody>{rows}</tbody></table>
    </section>
    <section class="card note"><label class="check"><input type="checkbox" data-ann data-ann-label="Email me a weekly digest" data-ann-cat="control" role="checkbox" aria-checked="false"> Email me a weekly digest</label>
      <button class="btn ghost" data-ann data-ann-label="Dismiss digest suggestion" data-ann-cat="control" role="button">Dismiss</button></section>
  </main>
</div>
"""
    css = f"""
.top{{border-bottom:1px solid var(--border)}} .navrow{{display:flex;align-items:center;justify-content:space-between;padding:15px 0;gap:16px}}
.shell{{display:grid;grid-template-columns:210px 1fr;gap:20px;padding:24px 0 50px;align-items:start}}
.side{{border:1px solid var(--border);display:flex;flex-direction:column;gap:6px;position:sticky;top:14px}}
.side strong{{margin-bottom:8px}}
.navitem{{text-align:left;background:transparent;border:0;color:var(--fg);padding:9px 10px;border-radius:8px;cursor:pointer;font-size:14px}}
.navitem.active{{background:color-mix(in srgb,var(--accent) 18%,transparent)}}
.switch{{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:10px;font-size:12px}}
.pagehead{{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-bottom:16px;flex-wrap:wrap}}
h1{{font-size:30px;letter-spacing:-.03em;margin:0 0 4px}} h2{{font-size:18px;margin:0}}
.grid.three{{grid-template-columns:repeat(3,1fr);margin-bottom:16px}}
.metric{{border:1px solid var(--border);display:flex;flex-direction:column;gap:4px}}
.metric strong{{font-size:26px;letter-spacing:-.02em}} .delta{{color:#22c55e;font-size:12px;font-weight:700}}
.tablecard{{border:1px solid var(--border);margin-bottom:16px}}
.tablehead{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px}}
table{{width:100%;border-collapse:collapse;font-size:13px}} th,td{{text-align:left;padding:10px 8px;border-top:1px solid var(--border)}}
th{{color:var(--muted);font-weight:600;font-size:12px}}
.linkbtn{{background:transparent;border:1px solid var(--border);color:var(--fg);border-radius:7px;padding:5px 9px;cursor:pointer}}
.input{{background:var(--bg);border:1px solid var(--border);color:var(--fg);border-radius:9px;padding:10px 12px}}
.select{{min-width:140px}}
.btn{{border:1px solid var(--border);background:var(--card);color:var(--fg);border-radius:9px;padding:10px 14px;font-weight:700;cursor:pointer}}
.btn.accent{{background:var(--accent);color:#07101e;border-color:transparent}}
.btn.ghost{{background:transparent}}
.check{{display:flex;gap:8px;align-items:center;font-size:13px}}
.note{{border:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;gap:12px}}
@media (max-width:900px){{.shell{{grid-template-columns:1fr}}.side{{display:none}}.grid.three{{grid-template-columns:1fr 1fr}}.wrap{{padding:16px}}h1{{font-size:24px}}}}
"""
    return html_doc(f"{name} — attributes", body, css, theme=theme)


async def capture(limit: int = 0) -> list[dict]:
    records: list[dict] = []
    pages = limit or 300
    async with Renderer() as renderer:
        for page_index in range(pages):
            rng = random.Random(20260400 + page_index)
            theme = pick_theme(rng)
            page_type = PAGE_TYPES[page_index % len(PAGE_TYPES)]
            vp = VIEWPORTS[page_index % 2]  # desktop/desktop/mobile cycle
            html_text = build_page(theme, page_type, page_index, rng)
            png, els = await renderer.capture(html_text, vp["name"], "[data-ann]", 40)
            # Keep only elements with a meaningful role or explicit control label.
            usable = [e for e in els if e.get("bbox_1000") and (e.get("role") or e.get("category") == "control")]
            if not usable:
                continue
            # Four targets spread across the page (nav, tabs, form, table) so the
            # role/ARIA distribution is not just the header links.
            step = max(1, len(usable) // 4)
            targets = usable[::step][:4]
            for t_index, target in enumerate(targets):
                others = [e for e in usable if e is not target][:4]
                anns = [annotation(target, instruction=f"Click the '{target['label']}' {target.get('role') or 'control'}")]
                for other in others[:3]:
                    anns.append(annotation(other))
                anns = [a for a in anns if a]
                role = target.get("role") or ("button" if target.get("tag") in ("button", "a") else "control")
                attrs = {
                    "tag": target.get("tag"),
                    "role": target.get("role"),
                    "aria_label": target.get("aria_label"),
                    "aria_expanded": target.get("aria_expanded"),
                    "aria_checked": target.get("aria_checked"),
                    "disabled": target.get("disabled"),
                    "text": target.get("text"),
                    "label": target.get("label"),
                }
                records.append(
                    make_record(
                        slug=SLUG,
                        png=png,
                        caption=f"{role} '{target['label']}' on {page_type[0]} · {vp['name']}",
                        task=f"Click the '{target['label']}' {role}",
                        anns=anns,
                        source_url=f"https://datto.local/gui-attributes/{page_index:04d}",
                        split_key=f"{theme['name']}|{page_type[0]}",
                        viewport=vp,
                        kind="ui",
                        license="Datto-Original-Capture",
                        attribution="Datto original capture, rendered locally from a deterministic UI fixture",
                        profile_fields={
                            "bbox_px": json.dumps(target["bbox_px"]),
                            "viewport_w": vp["width"],
                            "viewport_h": vp["height"],
                            "element_role": role,
                            "is_negative": False,
                            "ui_state": "default",
                            "recovery_action": "",
                        },
                        meta={
                            "page_type": page_type[0],
                            "page_id": f"p{page_index:04d}",
                            "target_index": t_index,
                            "attributes": attrs,
                            "aria_label": target.get("aria_label") or "",
                            "aria_expanded": target.get("aria_expanded") or "",
                            "aria_checked": target.get("aria_checked") or "",
                            "disabled": bool(target.get("disabled")),
                            "element_text": target.get("text") or "",
                            "split_group": f"p{page_index:04d}",
                        },
                        vlm=[
                            {"role": "user", "content": f"Click the '{target['label']}' {role}"},
                            {
                                "role": "assistant",
                                "content": f"<point>[[{target['point_1000'][0]}, {target['point_1000'][1]}]]</point> "
                                f"<box>[[{target['bbox_1000'][0]}, {target['bbox_1000'][1]}, {target['bbox_1000'][2]}, {target['bbox_1000'][3]}]]</box>",
                            },
                        ],
                        sample_id=f"{SLUG}_{page_index:04d}_{t_index}",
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
        "pages": len({r["meta"]["page_id"] for r in records}),
        "annotations": sum(len(r["annotations"]) for r in records),
        "roles": {role: sum(1 for r in records if r["element_role"] == role) for role in ROLES},
    }
    print(json.dumps(summary, indent=2) if args.json else summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
