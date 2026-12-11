#!/usr/bin/env python3
"""Pack 021 — form-validation-error-states.

Multi-step SaaS/checkout forms rendered in their error state: inline field
messages, red borders, and a disabled submit button, each with the exact
recovery instruction and the field/message coordinates.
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

SLUG = "021-form-validation-error-states"
TITLE = "Form Validation Error States (Inline Errors & Disabled Submit)"
PRICE = 49
THEME_SPLIT = {t["name"]: ("train" if i < 4 else ("val" if i == 4 else "test")) for i, t in enumerate(THEMES)}

FORM_TYPES = [
    ("Create workspace", ["Workspace name", "Work email", "Password", "Confirm password"]),
    ("Billing details", ["Full name", "Card number", "Expiry", "CVC", "Postal code"]),
    ("Shipping address", ["Full name", "Street address", "City", "Postal code", "Phone"]),
    ("Developer signup", ["Username", "Email", "Password", "Company"]),
    ("Invite teammate", ["Full name", "Email", "Role", "Message"]),
    ("Account settings", ["Display name", "Email", "New password", "Current password"]),
    ("KYC verification", ["Legal name", "Date of birth", "Country", "Document number"]),
    ("Checkout", ["Email", "Card number", "Expiry", "CVC", "Coupon code"]),
]

ERRORS = [
    ("email_format", "email", "Enter a valid email address, for example name@company.com."),
    ("password_short", "password", "Use at least 12 characters with one number and one symbol."),
    ("required_empty", "full_name", "This field is required. Enter your full legal name."),
    ("password_mismatch", "confirm_password", "The two passwords do not match. Re-enter the confirmation."),
    ("card_invalid", "card_number", "Enter a 16-digit card number without spaces or dashes."),
    ("expiry_invalid", "expiry", "Use the MM/YY format and a date in the future."),
    ("cvc_invalid", "cvc", "Enter the 3 or 4 digit security code from the back of the card."),
    ("postal_invalid", "postal_code", "Enter a 5-digit postal code, for example 10110."),
    ("phone_invalid", "phone", "Enter a phone number in international format, for example +62 812 3456 7890."),
    ("username_taken", "username", "That username is already taken. Try a suffix such as _studio or a number."),
    ("date_invalid", "date_of_birth", "Enter a date in YYYY-MM-DD format. You must be at least 18."),
    ("terms_unchecked", "terms", "Tick the terms checkbox to enable the submit button."),
]

PLACEHOLDERS = {
    "email": "name@company.com",
    "password": "12+ characters",
    "confirm_password": "repeat password",
    "full_name": "Jordan Lee",
    "card_number": "4242 4242 4242 4242",
    "expiry": "MM/YY",
    "cvc": "123",
    "postal_code": "10110",
    "phone": "+62 812 3456 7890",
    "username": "jordan_studio",
    "date_of_birth": "YYYY-MM-DD",
    "terms": "",
    "workspace": "Acme Studio",
    "street": "Jl. Sudirman 1",
    "city": "Jakarta",
    "company": "Acme",
    "role": "Developer",
    "message": "Welcome aboard",
    "coupon": "SPRING15",
    "current_password": "current password",
    "document_number": "A1234567",
    "country": "Indonesia",
}


def _field_key(label: str) -> str:
    return {
        "Workspace name": "workspace",
        "Work email": "email",
        "Email": "email",
        "Password": "password",
        "New password": "password",
        "Confirm password": "confirm_password",
        "Full name": "full_name",
        "Legal name": "full_name",
        "Card number": "card_number",
        "Expiry": "expiry",
        "CVC": "cvc",
        "Postal code": "postal_code",
        "Phone": "phone",
        "Username": "username",
        "Company": "company",
        "Role": "role",
        "Message": "message",
        "Display name": "full_name",
        "Current password": "current_password",
        "Date of birth": "date_of_birth",
        "Country": "country",
        "Document number": "document_number",
        "Street address": "street",
        "City": "city",
        "Coupon code": "coupon",
    }.get(label, label.lower().replace(" ", "_"))


def build_html(theme: dict, form: tuple, error: tuple, step: int, index: int, rng: random.Random) -> tuple[str, str, str, str]:
    form_title, labels = form
    error_key, field_key, fix = error
    # Pick the field matching the error, falling back to the first field.
    target_label = next((l for l in labels if _field_key(l) == field_key), labels[0])
    actual_key = _field_key(target_label)
    values = {k: "" for k in [_field_key(l) for l in labels]}
    values.update(
        {
            "email": "jordan.lee@",
            "password": "short",
            "confirm_password": "short2",
            "full_name": "",
            "card_number": "4242 4242",
            "expiry": "13/20",
            "cvc": "1",
            "postal_code": "101",
            "phone": "0812",
            "username": "jordan",
            "date_of_birth": "2014-01-01",
            "workspace": "",
            "street": "",
            "city": "",
            "company": "",
            "role": "",
            "message": "",
            "coupon": "EXPIRED",
            "current_password": "",
            "document_number": "",
            "country": "",
        }
    )
    values[actual_key] = values.get(actual_key) or "invalid"
    terms_bad = error_key == "terms_unchecked"
    disabled = bool(error_key in ("terms_unchecked", "required_empty")) or True  # any visible error keeps submit disabled
    fields = []
    for label in labels:
        key = _field_key(label)
        bad = key == actual_key or (terms_bad and key == "terms")
        val = values.get(key, "")
        if key == "terms":
            fields.append(
                f"""<label class="check {'bad' if bad else ''}" data-ann data-ann-label="Accept terms checkbox" data-ann-cat="{'target' if terms_bad else 'field'}" role="checkbox" aria-checked="false">
                <input type="checkbox" {'checked' if not bad else ''}> I agree to the Terms and Privacy Policy</label>"""
            )
            continue
        error_text = fix if bad else ""
        fields.append(
            f"""<div class="field {'bad' if bad else ''}">
              <label>{esc(label)}</label>
              <input class="input" value="{esc(val)}" placeholder="{esc(PLACEHOLDERS.get(key, ''))}"
                data-ann data-ann-label="{esc(label)} field" data-ann-cat="{'target' if bad else 'field'}"
                role="textbox" aria-invalid="{'true' if bad else 'false'}" aria-describedby="err-{key}">
              {f'<p class="errmsg" id="err-{key}" data-ann data-ann-label="{esc(error_text)}" data-ann-cat="error" role="alert">{esc(error_text)}</p>' if bad else ''}
            </div>"""
        )
    if terms_bad:
        fields.append(
            f"""<label class="check bad" data-ann data-ann-label="Accept terms checkbox" data-ann-cat="target" role="checkbox" aria-checked="false">
            <input type="checkbox"> I agree to the Terms and Privacy Policy</label>"""
        )
    else:
        fields.append(
            """<label class="check" data-ann data-ann-label="Accept terms checkbox" data-ann-cat="field" role="checkbox" aria-checked="true">
            <input type="checkbox" checked> I agree to the Terms and Privacy Policy</label>"""
        )
    submit_label = "Create workspace" if "workspace" in form_title.lower() else ("Pay now" if "billing" in form_title.lower() or "checkout" in form_title.lower() else "Continue")
    body = f"""
<header class="top"><div class="wrap navrow"><span class="brand">Northstar Cloud</span>
  <nav class="nav"><a href="#">Product</a><a href="#">Docs</a><a href="#">Pricing</a></nav>
  <button class="btn ghost small-btn" data-ann data-ann-label="Open help menu" data-ann-cat="control">Help</button>
</div></header>
<main class="wrap auth">
  <section class="pane">
    <div class="steps">
      <span class="step done">1 Account</span><span class="step active">2 {esc(form_title)}</span><span class="step">3 Review</span>
    </div>
    <h1>{esc(form_title)}</h1>
    <p class="muted">Step {step} of 3 · This form validates inline. Fix the highlighted field to continue.</p>
    <form class="card form" onsubmit="return false">
      {''.join(fields)}
      <div class="actions">
        <button class="btn accent" data-ann data-ann-label="{esc(submit_label)} button" data-ann-cat="submit" role="button" {'disabled' if disabled else ''}>{esc(submit_label)}</button>
        <button class="btn ghost" data-ann data-ann-label="Save and exit" data-ann-cat="control" type="button">Save &amp; exit</button>
      </div>
      <p class="small muted">We never store card details. Validation happens before any request is sent.</p>
    </form>
  </section>
  <aside class="card side">
    <span class="pill accent-soft">Inline validation</span>
    <h2>Why this step fails</h2>
    <p class="muted small">The submit button stays disabled until every field passes. Error text is attached to the field with <span class="mono">aria-describedby</span>.</p>
    <div class="mini">
      <div><strong>{index + 1}</strong><span class="muted small">fixture</span></div>
      <div><strong>{len(fields)}</strong><span class="muted small">fields</span></div>
      <div><strong>1</strong><span class="muted small">active error</span></div>
    </div>
  </aside>
</main>
"""
    css = f"""
.top{{border-bottom:1px solid var(--border)}} .navrow{{display:flex;align-items:center;justify-content:space-between;padding:16px 0}}
.auth{{display:grid;grid-template-columns:1.35fr .65fr;gap:26px;padding:34px 0 60px;align-items:start}}
.pane h1{{font-size:34px;letter-spacing:-.03em;margin:10px 0 6px}}
.steps{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}}
.step{{padding:6px 10px;border:1px solid var(--border);border-radius:999px;font-size:12px;color:var(--muted)}}
.step.done{{border-color:color-mix(in srgb,var(--accent) 45%,transparent);color:var(--fg)}}
.step.active{{background:var(--accent);color:#07101e;border-color:transparent;font-weight:700}}
.form{{border:1px solid var(--border);display:flex;flex-direction:column;gap:14px;margin-top:16px}}
.field{{display:flex;flex-direction:column;gap:6px}}
.field label{{font-size:13px;font-weight:600}}
.input{{background:var(--bg);border:1px solid var(--border);color:var(--fg);border-radius:10px;padding:12px 14px;width:100%}}
.field.bad .input{{border-color:#ef4444;box-shadow:0 0 0 3px rgba(239,68,68,.12)}}
.field.bad label{{color:#ef4444}}
.errmsg{{margin:0;color:#f87171;font-size:12px;font-weight:600}}
.check{{display:flex;gap:9px;align-items:center;font-size:13px;padding:10px 12px;border:1px solid var(--border);border-radius:10px}}
.check.bad{{border-color:#ef4444;background:rgba(239,68,68,.06)}}
.actions{{display:flex;gap:10px;align-items:center;margin-top:6px}}
.btn{{border:1px solid var(--border);background:var(--card);color:var(--fg);border-radius:10px;padding:11px 16px;font-weight:700}}
.btn.accent{{background:var(--accent);color:#07101e;border-color:transparent}}
.btn[disabled]{{opacity:.45;cursor:not-allowed}}
.btn.ghost{{background:transparent}}
.side{{border:1px solid var(--border);position:sticky;top:16px}}
.side h2{{font-size:18px;margin:10px 0 6px}}
.mini{{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:16px}}
.mini div{{background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:10px;display:flex;flex-direction:column}}
.mini strong{{font-size:20px}}
@media (max-width:800px){{.auth{{grid-template-columns:1fr}}.side{{display:none}}.pane h1{{font-size:28px}}.wrap{{padding:18px}}}}
"""
    return html_doc(f"{form_title} — validation", body, css, theme=theme), target_label, actual_key, fix


async def capture(limit: int = 0) -> list[dict]:
    records: list[dict] = []
    total = limit or 420
    async with Renderer() as renderer:
        for vp in VIEWPORTS:
            for i in range(total):
                rng = random.Random(20260300 + i)
                theme = pick_theme(rng)
                form = FORM_TYPES[i % len(FORM_TYPES)]
                field_keys = {_field_key(l) for l in form[1]} | {"terms"}
                compatible = [e for e in ERRORS if e[1] in field_keys]
                error = compatible[(i // len(FORM_TYPES)) % len(compatible)] if compatible else ERRORS[0]
                html_text, target_label, field_key, fix = build_html(theme, form, error, 2, i, rng)
                png, els = await renderer.capture(html_text, vp["name"], "[data-ann]", 40)
                target = next((e for e in els if e.get("category") == "target"), None)
                submit = next((e for e in els if e.get("category") == "submit"), None)
                err_el = next((e for e in els if e.get("category") == "error"), None)
                if not target or not submit:
                    continue
                anns = [annotation(target, category="target", instruction=f"Fix the {target_label}")]
                if err_el:
                    anns.append(annotation(err_el, category="error", instruction=fix))
                anns.append(annotation(submit, category="submit", instruction=fix))
                healthy = next((e for e in els if e.get("category") == "field"), None)
                if healthy:
                    anns.append(annotation(healthy, category="field"))
                anns = [a for a in anns if a]
                disabled = bool(submit.get("disabled"))
                form_title = form[0]
                state = "disabled" if disabled and error[0] == "terms_unchecked" else "error"
                messages = [
                    {"role": "user", "content": fix},
                    {
                        "role": "assistant",
                        "content": f"<point>[[{target['point_1000'][0]}, {target['point_1000'][1]}]]</point> "
                        f"<box>[[{target['bbox_1000'][0]}, {target['bbox_1000'][1]}, {target['bbox_1000'][2]}, {target['bbox_1000'][3]}]]</box>",
                    },
                ]
                records.append(
                    make_record(
                        slug=SLUG,
                        png=png,
                        caption=f"{form_title} · {error[0]} · {target_label} · {vp['name']}",
                        task="Fix the highlighted validation error, then resubmit the form" if state == "error" else "Enable the submit button by accepting the required terms",
                        anns=anns,
                        source_url=f"https://datto.local/form-validation/{i:04d}",
                        split_key=f"{theme['name']}|{form[0]}",
                        viewport=vp,
                        kind="ui",
                        license="Datto-Original-Capture",
                        attribution="Datto original capture, rendered locally from a deterministic form fixture",
                        profile_fields={
                            "bbox_px": json.dumps(target["bbox_px"]),
                            "viewport_w": vp["width"],
                            "viewport_h": vp["height"],
                            "element_role": target.get("role") or "textbox",
                            "is_negative": bool(target.get("disabled")),
                            "ui_state": state,
                            "recovery_action": fix,
                        },
                        meta={
                            "form_type": form_title,
                            "error_type": error[0],
                            "field_name": field_key,
                            "step": 2,
                            "submit_disabled": disabled,
                            "target_label": target_label,
                            "split_group": f"{theme['name']}|{form_title}",
                        },
                        vlm=messages,
                        sample_id=f"{SLUG}_{i:04d}_{vp['name'].replace('x', '-')}",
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
        "errors": sum(1 for r in records if r["ui_state"] == "error"),
        "disabled": sum(1 for r in records if r["ui_state"] == "disabled"),
        "annotations": sum(len(r["annotations"]) for r in records),
    }
    print(json.dumps(summary, indent=2) if args.json else summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
