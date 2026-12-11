"""Shared Playwright/HTML helpers for the Phase 2 generators.

Every pack is captured locally from a deterministic HTML fixture; nothing is
downloaded and no raw image is written to disk. A record is streamed straight
into `tools/factory_v2/stream_packer.py`.
"""

from __future__ import annotations

import asyncio
import html
import json
import random
import sys
from pathlib import Path
from typing import Any, Iterable

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from factory_v2.stream_packer import deterministic_split, encode_webp  # noqa: E402

VIEWPORTS = [
    {"name": "1440x900", "width": 1440, "height": 900, "is_mobile": False},
    {"name": "1366x768", "width": 1366, "height": 768, "is_mobile": False},
    {"name": "390x844", "width": 390, "height": 844, "is_mobile": True},
]

THEMES = [
    {"name": "midnight", "bg": "#0b1020", "fg": "#e7ebf5", "card": "#151b2e", "border": "#26304a", "accent": "#6d8cff", "muted": "#8b95ad"},
    {"name": "paper", "bg": "#f7f5ef", "fg": "#1c2333", "card": "#ffffff", "border": "#d9d4c7", "accent": "#b45309", "muted": "#6b6659"},
    {"name": "ocean", "bg": "#071a22", "fg": "#e4f4f7", "card": "#0d2833", "border": "#1d4450", "accent": "#2dd4bf", "muted": "#82a6ae"},
    {"name": "berry", "bg": "#fdf2f6", "fg": "#321526", "card": "#ffffff", "border": "#f0c9d8", "accent": "#be185d", "muted": "#7d5366"},
    {"name": "slate", "bg": "#111827", "fg": "#f3f4f6", "card": "#1f2937", "border": "#374151", "accent": "#f59e0b", "muted": "#9ca3af"},
    {"name": "mint", "bg": "#f0fdf7", "fg": "#12352a", "card": "#ffffff", "border": "#bbf7d0", "accent": "#059669", "muted": "#4b7a68"},
]

BASE_CSS = """
*{box-sizing:border-box}
html,body{margin:0;padding:0;min-height:100%}
body{font-family:Inter,ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;line-height:1.45}
button,input,select,textarea{font:inherit}
a{color:inherit;text-decoration:none}
.wrap{max-width:1180px;margin:0 auto;padding:28px 32px}
.brand{font-weight:800;letter-spacing:-.02em;font-size:19px}
.nav{display:flex;gap:22px;align-items:center}
.nav a{opacity:.75;font-size:14px}
.pill{display:inline-flex;align-items:center;gap:7px;border-radius:999px;padding:6px 12px;font-size:12px;font-weight:600}
.btn{border:0;border-radius:11px;padding:12px 18px;font-weight:700;cursor:pointer}
.card{border-radius:16px;padding:20px}
.grid{display:grid;gap:18px}
.muted{opacity:.72}
.small{font-size:12px}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
"""


def esc(value: Any) -> str:
    return html.escape(str(value or ""))


def html_doc(title: str, body: str, css: str = "", script: str = "", theme: dict | None = None) -> str:
    theme = theme or THEMES[0]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<style>
:root{{--bg:{theme['bg']};--fg:{theme['fg']};--card:{theme['card']};--border:{theme['border']};--accent:{theme['accent']};--muted:{theme['muted']}}}
{BASE_CSS}
body{{background:var(--bg);color:var(--fg)}}
{css}
</style></head><body>{body}<script>{script}</script></body></html>"""


# Returns every visible element matching the selector, with native pixels and
# 0-1000 normalized boxes. `clickable` is a real elementFromPoint hit test, so an
# overlay covering the target makes it false.
EXTRACT_JS = r"""
(params) => {
  const vw = window.innerWidth, vh = window.innerHeight;
  const out = [];
  const nodes = Array.from(document.querySelectorAll(params.selector || '[data-ann]'));
  for (const el of nodes) {
    if (out.length >= (params.max || 40)) break;
    const st = window.getComputedStyle(el);
    if (!st || st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) < 0.08) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 6 || r.height < 6) continue;
    if (r.right <= 0 || r.bottom <= 0 || r.left >= vw || r.top >= vh) continue;
    const x1 = Math.max(0, Math.round(r.left)), y1 = Math.max(0, Math.round(r.top));
    const x2 = Math.min(vw, Math.round(r.right)), y2 = Math.min(vh, Math.round(r.bottom));
    if (x2 - x1 < 6 || y2 - y1 < 6) continue;
    const cx = Math.min(vw - 1, Math.max(0, Math.round((x1 + x2) / 2)));
    const cy = Math.min(vh - 1, Math.max(0, Math.round((y1 + y2) / 2)));
    const top = document.elementFromPoint(cx, cy);
    const clickable = !!top && (top === el || el.contains(top) || top.contains(el));
    const text = (el.innerText || el.value || '').replace(/\s+/g, ' ').trim();
    const label = (el.dataset.annLabel || text || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.tagName.toLowerCase()).slice(0, 100);
    out.push({
      label,
      text: text.slice(0, 160),
      tag: el.tagName.toLowerCase(),
      role: el.getAttribute('role') || '',
      category: el.dataset.annCat || '',
      aria_label: el.getAttribute('aria-label') || '',
      aria_expanded: el.getAttribute('aria-expanded') || '',
      aria_checked: el.getAttribute('aria-checked') || '',
      disabled: Boolean(el.disabled) || el.getAttribute('aria-disabled') === 'true',
      clickable,
      bbox_px: [x1, y1, x2, y2],
      bbox_1000: [
        Math.max(0, Math.min(1000, Math.round(x1 / vw * 1000))),
        Math.max(0, Math.min(1000, Math.round(y1 / vh * 1000))),
        Math.max(0, Math.min(1000, Math.round(x2 / vw * 1000))),
        Math.max(0, Math.min(1000, Math.round(y2 / vh * 1000)))
      ],
      point_1000: [
        Math.max(0, Math.min(1000, Math.round(cx / vw * 1000))),
        Math.max(0, Math.min(1000, Math.round(cy / vh * 1000)))
      ]
    });
  }
  return out;
}
"""


class Renderer:
    """One Chromium, one context per viewport, one page per context."""

    def __init__(self, viewports: Iterable[dict] = VIEWPORTS):
        self.viewports = {v["name"]: v for v in viewports}
        self._pw = None
        self.browser = None
        self.contexts: dict[str, Any] = {}
        self.pages: dict[str, Any] = {}

    async def __aenter__(self):
        from playwright.async_api import async_playwright

        self._pw = await async_playwright().start()
        self.browser = await self._pw.chromium.launch(
            headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        return self

    async def __aexit__(self, *exc):
        for page in self.pages.values():
            try:
                await page.close()
            except Exception:
                pass
        for ctx in self.contexts.values():
            try:
                await ctx.close()
            except Exception:
                pass
        if self.browser:
            await self.browser.close()
        if self._pw:
            await self._pw.stop()

    async def page(self, viewport_name: str):
        if viewport_name not in self.pages:
            vp = self.viewports[viewport_name]
            ctx = await self.browser.new_context(
                viewport={"width": vp["width"], "height": vp["height"]},
                is_mobile=vp["is_mobile"],
                has_touch=vp["is_mobile"],
                device_scale_factor=1,
            )
            self.contexts[viewport_name] = ctx
            self.pages[viewport_name] = await ctx.new_page()
        return self.pages[viewport_name]

    async def capture(self, html_text: str, viewport_name: str = "1440x900", selector: str = "[data-ann]", max_items: int = 40):
        page = await self.page(viewport_name)
        await page.set_content(html_text, wait_until="load")
        await page.wait_for_timeout(35)
        elements = await page.evaluate(EXTRACT_JS, {"selector": selector, "max": max_items})
        png = await page.screenshot(type="png")
        return png, elements or []


def annotation(el: dict, *, category: str | None = None, instruction: str | None = None) -> dict | None:
    box = el.get("bbox_1000") or []
    if len(box) != 4:
        return None
    x1, y1, x2, y2 = [int(v) for v in box]
    if not (0 <= x1 < x2 <= 1000 and 0 <= y1 < y2 <= 1000):
        return None
    label = (el.get("label") or el.get("text") or "element").strip()[:90]
    point = el.get("point_1000") or [int(round((x1 + x2) / 2)), int(round((y1 + y2) / 2))]
    return {
        "label": label,
        "category": category or el.get("category") or "control",
        "text": (el.get("text") or label)[:140],
        "bbox_1000": [x1, y1, x2, y2],
        "point_1000": [int(point[0]), int(point[1])],
        "element_modality": "text" if any(ch.isalnum() for ch in label) else "icon",
        "instruction": instruction or f"Click the '{label}' control",
        "role": el.get("role") or "",
        "aria_label": el.get("aria_label") or "",
        "clickable": bool(el.get("clickable")),
        "disabled": bool(el.get("disabled")),
    }


def vlm_messages(anns: list[dict], instruction: str | None = None, limit: int = 4) -> list[dict]:
    picked = [a for a in anns if a.get("bbox_1000")][:limit]
    msgs = []
    for i, a in enumerate(picked):
        cx, cy = a["point_1000"]
        x1, y1, x2, y2 = a["bbox_1000"]
        text = instruction if i == 0 and instruction else a.get("instruction") or f"Click the '{a['label']}' control"
        msgs.append({"role": "user", "content": text})
        msgs.append({"role": "assistant", "content": f"<point>[[{cx}, {cy}]]</point> <box>[[{x1}, {y1}, {x2}, {y2}]]</box>"})
    return msgs


def make_record(
    *,
    slug: str,
    png: bytes,
    caption: str,
    task: str,
    anns: list[dict],
    source_url: str,
    split_key: str,
    viewport: dict,
    kind: str = "ui",
    license: str = "Datto-Original-Capture",
    attribution: str = "Datto original capture, rendered locally from an HTML fixture",
    profile_fields: dict | None = None,
    meta: dict | None = None,
    vlm: list[dict] | None = None,
    sample_id: str | None = None,
    split: str | None = None,
) -> dict:
    webp, width, height = encode_webp(png)
    clean_anns = [a for a in anns if a and a.get("bbox_1000")]
    rec = {
        "sample_id": sample_id or f"{slug}_{random_token(split_key)}",
        "source_url": source_url,
        "license": license,
        "attribution": attribution,
        "kind": kind,
        "image_bytes": webp,
        "width": width,
        "height": height,
        "caption": caption[:300],
        "task": task[:400],
        "annotations": clean_anns,
        "vlm_messages": vlm if vlm is not None else vlm_messages(clean_anns),
        "split": split or deterministic_split(split_key),
        "meta": {
            "viewport": {"name": viewport["name"], "width": viewport["width"], "height": viewport["height"]},
            **(meta or {}),
        },
        **(profile_fields or {}),
    }
    return rec


def random_token(key: str) -> str:
    # Stable, short, collision-safe enough for a sample id.
    import hashlib

    return hashlib.sha1(str(key).encode()).hexdigest()[:12]


def pick_theme(rng: random.Random) -> dict:
    return rng.choice(THEMES)


def parse_iso_week() -> str:
    from datetime import date

    iso = date.today().isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def assign_group_splits(records: list[dict], key: str = "split_group", ratios=(0.8, 0.1, 0.1)) -> dict:
    """Allocate whole groups to train/val/test so row counts land near 80/10/10."""
    groups: dict[str, list[int]] = {}
    for i, rec in enumerate(records):
        group = str((rec.get("meta") or {}).get(key) or rec.get("sample_id") or i)
        groups.setdefault(group, []).append(i)
    total = len(records)
    target_train = round(total * ratios[0])
    target_val = round(total * (ratios[0] + ratios[1]))
    cumulative = 0
    counts = {"train": 0, "val": 0, "test": 0}
    for group in sorted(groups):
        indices = groups[group]
        split = "train" if cumulative < target_train else ("val" if cumulative < target_val else "test")
        for i in indices:
            records[i]["split"] = split
        cumulative += len(indices)
        counts[split] += len(indices)
    return counts
