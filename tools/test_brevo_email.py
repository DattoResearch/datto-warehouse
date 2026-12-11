#!/usr/bin/env python3
"""Manual Brevo email probe — disabled unless --send-to is passed.

    python3 tools/test_brevo_email.py                      # status only
    python3 tools/test_brevo_email.py --send-to you@x.com  # sends one test email

Reads Important.env / important.env through tools/infra_sync.py. Values are
never printed; only status codes and a provider message id.
"""

from __future__ import annotations

import argparse
import json
import smtplib
import ssl
import sys
import urllib.error
import urllib.request
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from infra_sync import parse_env_file, resolve_env_file  # noqa: E402


def send_with_api(env, to: str, subject: str, text: str) -> tuple[bool, str]:
    sender = env.get("BREVO_FROM_EMAIL")
    if not sender:
        return False, "BREVO_FROM_EMAIL is not set"
    payload = {
        "sender": {"email": sender, "name": env.get("BREVO_FROM_NAME") or "Datto Research"},
        "to": [{"email": to}],
        "subject": subject,
        "textContent": text,
    }
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode(),
        headers={"api-key": env.get("BREVO_API_KEY"), "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20, context=ssl.create_default_context()) as res:
            body = json.loads(res.read(1024 * 1024) or b"{}")
        return True, f"HTTP {res.status} · messageId={body.get('messageId', '—')}"
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}"
    except Exception as exc:
        return False, type(exc).__name__


def send_with_smtp(env, to: str, subject: str, text: str) -> tuple[bool, str]:
    user = env.get("BREVO_SMTP_USER")
    key = env.get("BREVO_SMTP_KEY")
    sender = env.get("BREVO_FROM_EMAIL")
    if not (user and key and sender):
        return False, "SMTP needs BREVO_SMTP_USER, BREVO_SMTP_KEY and BREVO_FROM_EMAIL"
    msg = EmailMessage()
    msg["From"] = f"{env.get('BREVO_FROM_NAME') or 'Datto Research'} <{sender}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    try:
        with smtplib.SMTP("smtp-relay.brevo.com", 587, timeout=20) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(user, key)
            smtp.send_message(msg)
        return True, "SMTP 250 accepted"
    except smtplib.SMTPException as exc:
        return False, f"SMTP {exc.__class__.__name__}"
    except Exception as exc:
        return False, type(exc).__name__


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Brevo status / manual test email.")
    ap.add_argument("--env-file", default="")
    ap.add_argument("--send-to", default="", help="recipient; nothing is sent without this flag")
    ap.add_argument("--subject", default="Datto — Brevo test email")
    ap.add_argument("--smtp", action="store_true", help="use SMTP instead of the REST API")
    args = ap.parse_args(argv)

    env_path = resolve_env_file(args.env_file)
    env = parse_env_file(env_path)
    print(f"env file: {env_path}")
    print(f"  BREVO_API_KEY   : {'SET' if env.has('BREVO_API_KEY') else 'MISSING'}")
    print(f"  BREVO_SMTP_KEY  : {'SET' if env.has('BREVO_SMTP_KEY') else 'MISSING'}")
    print(f"  BREVO_FROM_EMAIL: {'SET' if env.has('BREVO_FROM_EMAIL') else 'MISSING'}")
    if not args.send_to:
        print("\nstatus only — pass --send-to you@example.com to send one test email.")
        return 0

    text = "This is a manual Brevo test from the Datto warehouse tooling. No customer data is attached."
    if args.smtp:
        ok, detail = send_with_smtp(env, args.send_to, args.subject, text)
    else:
        ok, detail = send_with_api(env, args.send_to, args.subject, text)
    print(f"\nsend: {'OK' if ok else 'FAIL'} — {detail}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
