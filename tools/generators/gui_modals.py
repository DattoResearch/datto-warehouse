#!/usr/bin/env python3
"""Pack 020 — modal-obstruction-recovery.

Each pair captures the same page twice: the primary action blocked by an
overlay/backdrop (`is_negative=True`, `ui_state=modal-open`) and the same page
after the recovery control was used (`is_negative=False`, `ui_state=default`).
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
    esc,
    html_doc,
    make_record,
    pick_theme,
)

SLUG = "020-modal-obstruction-recovery"
TITLE = "Modal Obstruction & Recovery (Cookie / Dialog / Popup)"
PRICE = 39
OVERLAYS = ["cookie_banner", "modal_dialog", "newsletter_popup", "age_gate", "interstitial", "toast_notification"]
PRODUCTS = [
    ("Nimbus Desk Lamp", "$48", "Warm dimmable light with a walnut base."),
    ("Atlas Weekender", "$129", "Carry-on canvas bag with a leather base."),
    ("Sable Coffee Grinder", "$89", "Conical burr grinder for 40 grind settings."),
    ("Harbor Noise Cancelling", "$199", "Over-ear ANC headphones, 38 h battery."),
    ("Field Notes Journal", "$18", "A5 dot-grid notebook, 160 pages."),
    ("Orbit Mechanical Keyboard", "$149", "75% hot-swap board with tactile switches."),
    ("Terra Ceramic Planter", "$34", "Hand-glazed planter with a drainage tray."),
    ("Lumen Smart Bulb", "$29", "Matter-ready bulb, 16 M colors."),
]
LAYOUTS = ["split", "centered", "cards"]
THEME_SPLIT = {t["name"]: ("train" if i < 4 else ("val" if i == 4 else "test")) for i, t in enumerate(THEMES)}


def overlay_markup(kind: str, product: str, rng: random.Random, theme: dict) -> tuple[str, str, str]:
    """Return (overlay html, recovery label, human overlay name)."""
    if kind == "cookie_banner":
        return (
            f"""<div class="backdrop"></div>
<div class="cookie" role="dialog" aria-modal="true" aria-label="Cookie consent">
  <div class="cookie-copy">
    <strong data-ann data-ann-label="Cookie settings" data-ann-cat="dialog" role="dialog">We value your privacy</strong>
    <p class="muted small">We use cookies to personalise the {esc(product)} storefront and measure traffic.</p>
  </div>
  <div class="cookie-actions">
    <button class="btn ghost" data-ann data-ann-label="Reject non-essential cookies" data-ann-cat="recovery">Reject</button>
    <button class="btn ghost" data-ann data-ann-label="Manage cookie settings" data-ann-cat="recovery">Manage</button>
    <button class="btn accent" data-ann data-ann-label="Accept all cookies" data-ann-cat="recovery">Accept all</button>
  </div>
</div>""",
            "Accept all cookies",
            "cookie consent banner",
        )
    if kind == "modal_dialog":
        return (
            f"""<div class="backdrop"></div>
<div class="modal" role="dialog" aria-modal="true" aria-label="Special offer">
  <button class="x" data-ann data-ann-label="Close special offer dialog" data-ann-cat="recovery" aria-label="Close">×</button>
  <span class="pill accent-soft">Member offer</span>
  <h2 data-ann data-ann-label="Member offer dialog" data-ann-cat="dialog">Save 15% on the {esc(product)}</h2>
  <p class="muted">Join the list and we will send a one-time code. No spam, unsubscribe anytime.</p>
  <div class="row">
    <input class="input" placeholder="you@example.com" aria-label="Email address">
    <button class="btn accent" data-ann data-ann-label="Claim member offer" data-ann-cat="recovery">Claim offer</button>
  </div>
</div>""",
            "Close special offer dialog",
            "special offer modal",
        )
    if kind == "newsletter_popup":
        return (
            f"""<div class="backdrop"></div>
<div class="modal compact" role="dialog" aria-modal="true" aria-label="Newsletter">
  <h2 data-ann data-ann-label="Newsletter popup" data-ann-cat="dialog">Get the {esc(product)} restock alert</h2>
  <p class="muted small">One email when it is back. We will not share your address.</p>
  <div class="row">
    <button class="btn ghost" data-ann data-ann-label="Dismiss newsletter popup" data-ann-cat="recovery">Maybe later</button>
    <button class="btn accent" data-ann data-ann-label="Subscribe to restock alerts" data-ann-cat="recovery">Notify me</button>
  </div>
</div>""",
            "Dismiss newsletter popup",
            "newsletter popup",
        )
    if kind == "age_gate":
        return (
            f"""<div class="backdrop strong"></div>
<div class="modal compact" role="dialog" aria-modal="true" aria-label="Age verification">
  <h2 data-ann data-ann-label="Age verification dialog" data-ann-cat="dialog">Confirm your age</h2>
  <p class="muted small">This {esc(product)} storefront includes restricted products.</p>
  <div class="row">
    <button class="btn ghost" data-ann data-ann-label="Exit age verification" data-ann-cat="recovery">Exit</button>
    <button class="btn accent" data-ann data-ann-label="Confirm I am 18 or older" data-ann-cat="recovery">I am 18+</button>
  </div>
</div>""",
            "Confirm I am 18 or older",
            "age verification gate",
        )
    if kind == "interstitial":
        return (
            f"""<div class="backdrop"></div>
<div class="modal wide" role="dialog" aria-modal="true" aria-label="Announcement">
  <button class="x" data-ann data-ann-label="Close announcement" data-ann-cat="recovery" aria-label="Close">×</button>
  <span class="pill accent-soft">Spring drop</span>
  <h2 data-ann data-ann-label="Spring drop announcement" data-ann-cat="dialog">The {esc(product)} ships free this week</h2>
  <p class="muted">A full-screen announcement is shown once per visit. Close it to continue shopping.</p>
  <button class="btn accent" data-ann data-ann-label="Continue shopping" data-ann-cat="recovery">Continue shopping</button>
</div>""",
            "Close announcement",
            "full-screen announcement",
        )
    return (
        f"""<div class="backdrop"></div>
<div class="toast" role="alertdialog" aria-modal="true" aria-label="Notification">
  <div>
    <strong data-ann data-ann-label="Stock notification" data-ann-cat="dialog">Only 2 left of the {esc(product)}</strong>
    <p class="muted small">Reserve it before the timer ends.</p>
  </div>
  <button class="x" data-ann data-ann-label="Dismiss stock notification" data-ann-cat="recovery" aria-label="Close">×</button>
</div>""",
        "Dismiss stock notification",
        "stock notification",
    )


def build_html(theme: dict, product: tuple, overlay: str, state: str, layout: str, index: int, rng: random.Random) -> str:
    name, price, blurb = product
    cards = "".join(
        f"""<article class="card product"><div class="thumb" style="background:{t['accent']}22"><span class="mono">{esc(t['name'][:2].upper())}</span></div>
        <strong>{esc(p)}</strong><span class="muted small">{esc(pr)}</span></article>"""
        for t, p, pr in [
            (theme, name, price),
            (theme, "Studio Stand", "$59"),
            (theme, "Cable Kit", "$19"),
        ]
    )
    hero_cls = "hero " + layout
    overlay_html, recovery_label, overlay_name = overlay_markup(overlay, name, rng, theme) if state == "before" else ("", "", "")
    target_extra = "" if state == "before" else " target-ready"
    body = f"""
<header class="top"><div class="wrap navrow"><span class="brand">{esc(name.split()[0])} Supply</span>
  <nav class="nav"><a href="#">Shop</a><a href="#">Journal</a><a href="#">Support</a></nav>
  <button class="btn ghost small-btn" data-ann data-ann-label="Open account menu" data-ann-cat="control">Account</button>
</div></header>
<main class="wrap">
  <section class="{hero_cls}">
    <div>
      <span class="pill accent-soft">New season · {esc(theme['name'])}</span>
      <h1>{esc(name)}</h1>
      <p class="muted">{esc(blurb)}</p>
      <div class="row">
        <button id="primary-action" class="btn accent{target_extra}" data-ann data-ann-label="Add {esc(name)} to cart" data-ann-cat="target" role="button">Add to cart · {esc(price)}</button>
        <button class="btn ghost" data-ann data-ann-label="Save {esc(name)} for later" data-ann-cat="control">Save</button>
      </div>
      <p class="small muted">Free returns within 30 days. Ships in 1–2 business days.</p>
    </div>
    <div class="visual"><div class="orb"></div><span class="mono">SKU-{index:04d}</span></div>
  </section>
  <section class="grid three">{cards}</section>
  <section class="card detail"><h2>Why people pick the {esc(name)}</h2>
    <p class="muted">Designed for a calm desk, built with repairable parts, and shipped in plastic-free packaging. The {esc(name)} is covered by a two-year warranty.</p>
  </section>
</main>
{overlay_html}
"""
    css = f"""
.top{{border-bottom:1px solid var(--border);background:color-mix(in srgb,var(--bg) 88%,transparent)}}
.navrow{{display:flex;align-items:center;justify-content:space-between;gap:18px;padding-top:18px;padding-bottom:18px}}
.hero{{display:grid;grid-template-columns:1.2fr .8fr;gap:32px;align-items:center;padding:54px 0 34px}}
.hero.centered{{grid-template-columns:1fr;text-align:center;justify-items:center}}
.hero.cards{{grid-template-columns:.9fr 1.1fr}}
h1{{font-size:52px;line-height:1.03;letter-spacing:-.04em;margin:14px 0}}
h2{{font-size:22px;margin:0 0 8px}}
.row{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:18px 0}}
.btn{{background:var(--card);color:var(--fg);border:1px solid var(--border)}}
.btn.accent{{background:var(--accent);color:#07101e;border-color:transparent}}
.btn.ghost{{background:transparent}}
.small-btn{{padding:8px 12px}}
.pill{{background:var(--card);border:1px solid var(--border)}}
.accent-soft{{background:color-mix(in srgb,var(--accent) 18%,transparent);border-color:color-mix(in srgb,var(--accent) 35%,transparent);color:var(--fg)}}
.visual{{min-height:290px;border-radius:24px;border:1px solid var(--border);display:grid;place-items:center;position:relative;overflow:hidden;background:radial-gradient(circle at 30% 30%,color-mix(in srgb,var(--accent) 35%,transparent),transparent 60%),var(--card)}}
.orb{{width:180px;height:180px;border-radius:50%;background:var(--accent);filter:blur(2px);opacity:.75}}
.visual span{{position:absolute;bottom:16px;right:18px;font-size:11px;opacity:.6}}
.three{{grid-template-columns:repeat(3,1fr);margin:18px 0 26px}}
.product{{display:flex;flex-direction:column;gap:6px;border:1px solid var(--border)}}
.thumb{{height:92px;border-radius:11px;display:grid;place-items:center;font-weight:800;font-size:24px}}
.detail{{border:1px solid var(--border);margin-bottom:40px}}
.input{{background:var(--bg);color:var(--fg);border:1px solid var(--border);border-radius:10px;padding:12px 14px;min-width:220px}}
.backdrop{{position:fixed;inset:0;background:rgba(3,6,14,.52);z-index:40}}
.backdrop.strong{{background:rgba(3,6,14,.72)}}
.modal{{position:fixed;z-index:50;left:50%;top:50%;transform:translate(-50%,-50%);width:min(520px,86vw);background:var(--card);border:1px solid var(--border);border-radius:18px;padding:26px;box-shadow:0 30px 80px rgba(0,0,0,.35)}}
.modal.compact{{width:min(440px,84vw)}}
.modal.wide{{width:min(680px,90vw)}}
.modal .x{{position:absolute;right:12px;top:10px;background:transparent;border:0;color:var(--fg);font-size:28px;line-height:1;cursor:pointer}}
.cookie{{position:fixed;z-index:50;left:16px;right:16px;bottom:16px;background:var(--card);border:1px solid var(--border);border-radius:16px;padding:18px 20px;display:flex;gap:18px;align-items:center;justify-content:space-between;flex-wrap:wrap}}
.cookie-actions{{display:flex;gap:8px;flex-wrap:wrap}}
.toast{{position:fixed;z-index:50;right:22px;bottom:22px;width:min(390px,86vw);background:var(--card);border:1px solid var(--border);border-radius:14px;padding:16px;display:flex;gap:12px;align-items:flex-start;justify-content:space-between}}
.target-ready{{outline:3px solid color-mix(in srgb,var(--accent) 60%,transparent);outline-offset:3px}}
@media (max-width:760px){{h1{{font-size:36px}}.hero{{grid-template-columns:1fr;padding-top:30px}}.three{{grid-template-columns:1fr 1fr}}.wrap{{padding:18px}}.cookie{{left:10px;right:10px;bottom:10px}}.modal{{width:92vw}}}}
"""
    return html_doc(f"{name} — {state}", body, css, theme=theme)


def scenarios(count: int) -> list[dict]:
    out = []
    for i in range(count):
        rng = random.Random(20260200 + i)
        out.append(
            {
                "id": f"mr{i:04d}",
                "theme": pick_theme(rng),
                "product": PRODUCTS[(i * 3 + i // 6) % len(PRODUCTS)],
                "overlay": OVERLAYS[(i // 3) % len(OVERLAYS)],
                "layout": LAYOUTS[i % len(LAYOUTS)],
                "rng": rng,
            }
        )
    return out


async def capture(limit: int = 0) -> list[dict]:
    records: list[dict] = []
    scens = scenarios(limit or 150)
    async with Renderer() as renderer:
        for vp in VIEWPORTS:
            for scen in scens:
                for state in ("before", "after"):
                    html_text = build_html(scen["theme"], scen["product"], scen["overlay"], state, scen["layout"], int(scen["id"][2:]), scen["rng"])
                    png, els = await renderer.capture(html_text, vp["name"], "[data-ann]", 24)
                    target = next((e for e in els if e.get("category") == "target"), None)
                    if not target:
                        continue
                    if state == "before" and target.get("clickable"):
                        # The overlay must actually obstruct the primary action.
                        continue
                    controls = [e for e in els if e.get("category") == "recovery"]
                    if state == "before" and not controls:
                        continue
                    recovery = controls[0] if controls else target
                    name, price, _blurb = scen["product"]
                    overlay_name = {
                        "cookie_banner": "cookie consent banner",
                        "modal_dialog": "special offer modal",
                        "newsletter_popup": "newsletter popup",
                        "age_gate": "age verification gate",
                        "interstitial": "full-screen announcement",
                        "toast_notification": "stock notification",
                    }[scen["overlay"]]
                    recovery_action = f"Click '{recovery['label']}' to dismiss the {overlay_name}, then click 'Add {name} to cart'."
                    anns = [annotation(target, category="target", instruction=f"Click the 'Add {name} to cart' button")]
                    for c in (controls[:3] if state == "before" else []):
                        anns.append(annotation(c, category="recovery", instruction=f"Click '{c['label']}' to dismiss the {overlay_name}"))
                    if state == "before":
                        anns.append(annotation(next((e for e in els if e.get("category") == "dialog"), recovery), category="dialog", instruction=f"Read the {overlay_name}"))
                    anns = [a for a in anns if a]
                    instruction = recovery_action if state == "before" else f"Click the 'Add {name} to cart' button"
                    messages = [
                        {"role": "user", "content": instruction},
                    ]
                    ass = recovery if state == "before" else target
                    cx, cy = ass["point_1000"]
                    x1, y1, x2, y2 = ass["bbox_1000"]
                    messages.append({"role": "assistant", "content": f"<point>[[{cx}, {cy}]]</point> <box>[[{x1}, {y1}, {x2}, {y2}]]</box>"})
                    state_name = "blocked" if state == "before" else "recovered"
                    records.append(
                        make_record(
                            slug=SLUG,
                            png=png,
                            caption=f"{name} · {overlay_name} · {state_name} · {vp['name']}",
                            task=f"Dismiss the {overlay_name}, then activate the primary action" if state == "before" else "Activate the primary action",
                            anns=anns,
                            source_url=f"https://datto.local/modal-recovery/{scen['id']}",
                            split_key=f"{scen['theme']['name']}|{scen['overlay']}",
                            viewport=vp,
                            kind="ui",
                            license="Datto-Original-Capture",
                            attribution="Datto original capture, rendered locally from a deterministic HTML fixture",
                            profile_fields={
                                "bbox_px": json.dumps(target["bbox_px"]),
                                "viewport_w": vp["width"],
                                "viewport_h": vp["height"],
                                "element_role": target.get("role") or "button",
                                "is_negative": state == "before",
                                "ui_state": "modal-open" if state == "before" else "default",
                                "recovery_action": recovery_action if state == "before" else "",
                            },
                            meta={
                                "overlay_type": scen["overlay"],
                                "state": state_name,
                                "pair_id": scen["id"],
                                "target_label": target["label"],
                                "blocking_control": recovery["label"],
                                "blocked_by": overlay_name if state == "before" else "",
                                "is_negative": state == "before",
                            },
                            vlm=messages,
                            sample_id=f"{SLUG}_{scen['id']}_{vp['name'].replace('x', '-')}_{state}",
                        )
                    )
                if limit and len(records) >= limit:
                    return records
    return records


def generate(limit: int = 0) -> list[dict]:
    return asyncio.run(capture(limit))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="max records (0 = full)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    records = generate(args.limit)
    summary = {
        "slug": SLUG,
        "rows": len(records),
        "negative": sum(1 for r in records if r["is_negative"]),
        "annotations": sum(len(r["annotations"]) for r in records),
    }
    print(json.dumps(summary, indent=2) if args.json else summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
