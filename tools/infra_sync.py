#!/usr/bin/env python3
"""Local infrastructure sync for Datto — reads credentials, never prints them.

Supports two input shapes:

1. A normal dotenv file:            KEY=value
2. The human-formatted notes file:  labels followed by a value line, e.g.
       Your API Token
       <token>
       Paypal Sandbox :
       Client ID: <id>
       Secret Key: <secret>

Only key *names* and STATUS are ever written to stdout/stderr. Values are used
solely for (a) a light API check and (b) a Pages secrets PATCH.

Usage
    python3 tools/infra_sync.py --check
    python3 tools/infra_sync.py --check --offline
    python3 tools/infra_sync.py --sync-secrets --env preview --dry-run
    python3 tools/infra_sync.py --sync-secrets --env production
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO.parents[1]  # "Project Cashflow 2"
DEFAULT_PROJECT = "datto-warehouse"
TIMEOUT = 20

CANONICAL_KEYS = (
    "CLOUDFLARE_API_TOKEN",
    "CLOUDFLARE_ACCOUNT_ID",
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "R2_ENDPOINT",
    "PAYPAL_SANDBOX_CLIENT_ID",
    "PAYPAL_SANDBOX_SECRET",
    "PAYPAL_LIVE_CLIENT_ID",
    "PAYPAL_LIVE_SECRET",
    "BREVO_API_KEY",
    "BREVO_SMTP_KEY",
    "BREVO_FROM_EMAIL",
    "BREVO_FROM_NAME",
    "OPENCODE_API_KEY",
)

LABEL_MAP = {
    "cloudflare": {
        "your api token": "CLOUDFLARE_API_TOKEN",
        "api token": "CLOUDFLARE_API_TOKEN",
        "token": "CLOUDFLARE_API_TOKEN",
        "account id": "CLOUDFLARE_ACCOUNT_ID",
        "access key id": "R2_ACCESS_KEY_ID",
        "secret access key": "R2_SECRET_ACCESS_KEY",
        "s3 api endpoint": "R2_ENDPOINT",
        "endpoint": "R2_ENDPOINT",
    },
    "sandbox": {
        "client id": "PAYPAL_SANDBOX_CLIENT_ID",
        "secret key": "PAYPAL_SANDBOX_SECRET",
        "secret": "PAYPAL_SANDBOX_SECRET",
    },
    "live": {
        "client id": "PAYPAL_LIVE_CLIENT_ID",
        "client id ": "PAYPAL_LIVE_CLIENT_ID",
        "secret key": "PAYPAL_LIVE_SECRET",
        "secret": "PAYPAL_LIVE_SECRET",
    },
    "brevo": {
        "smtp key": "BREVO_SMTP_KEY",
        "api key": "BREVO_API_KEY",
    },
    None: {
        "opencode api key": "OPENCODE_API_KEY",
        "brevo api key": "BREVO_API_KEY",
        "brevo smtp key": "BREVO_SMTP_KEY",
        "from email": "BREVO_FROM_EMAIL",
        "sender email": "BREVO_FROM_EMAIL",
        "from name": "BREVO_FROM_NAME",
        "sender name": "BREVO_FROM_NAME",
    },
}


@dataclass
class EnvFile:
    path: Path
    values: dict[str, str] = field(default_factory=dict)
    skipped_lines: int = 0

    def get(self, key: str, default: str = "") -> str:
        return self.values.get(key, default)

    def has(self, key: str) -> bool:
        return bool(self.values.get(key, "").strip())


def _clean_value(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        value = value[1:-1].strip()
    return value


def _section_for(line: str) -> str | None:
    low = line.strip().lower().rstrip(":")
    if low.startswith("paypal sandbox") or low in ("paypal sandbox", "sandbox"):
        return "sandbox"
    if low.startswith("paypal live") or low in ("paypal live", "live"):
        return "live"
    if low.startswith("brevo"):
        return "brevo"
    if low == "cloudflare" or low.startswith("cloudflare "):
        return "cloudflare"
    return None


def parse_env_file(path: str | Path) -> EnvFile:
    """Parse dotenv or the notes format. Never logs a value."""
    p = Path(path)
    env = EnvFile(path=p)
    if not p.exists():
        return env

    section: str | None = None
    pending: str | None = None
    for raw_line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # dotenv wins whenever it is unambiguous
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*\s*=", line):
            key, value = line.split("=", 1)
            env.values[key.strip()] = _clean_value(value)
            pending = None
            continue

        new_section = _section_for(line)
        if new_section and ":" not in line.replace("://", ""):
            section = new_section
            pending = None
            continue

        # "Label: value" (the two PayPal sections use this shape)
        if ":" in line and "://" not in line:
            label, value = line.split(":", 1)
            header_section = _section_for(label)
            if header_section and not value.strip():
                section = header_section
                pending = None
                continue
            key = LABEL_MAP.get(section, {}).get(label.strip().lower())
            if key is None:
                key = LABEL_MAP[None].get(label.strip().lower())
            if key:
                value = _clean_value(value)
                if value:
                    env.values[key] = value
                    pending = None
                else:
                    pending = key
                continue

        # A bare label followed by a bare value line
        key = LABEL_MAP.get(section, {}).get(line.lower())
        if key is None:
            key = LABEL_MAP[None].get(line.lower())
        if key:
            pending = key
            continue

        if pending:
            env.values[pending] = _clean_value(line)
            pending = None
        else:
            env.skipped_lines += 1
    return env


def resolve_env_file(explicit: str = "") -> Path:
    candidates = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    if os.environ.get("DATTO_IMPORTANT_ENV"):
        candidates.append(Path(os.environ["DATTO_IMPORTANT_ENV"]).expanduser())
    candidates += [
        PROJECT_ROOT / "important.env",
        PROJECT_ROOT / "Important.env",
        REPO / "important.env",
        REPO / "Important.env",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict | None = None,
    body: dict | None = None,
    timeout: int = TIMEOUT,
) -> tuple[int, dict, str]:
    data = json.dumps(body).encode() if body is not None else None
    hdrs = {"User-Agent": "datto-infra-sync/1.0", "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    if data is not None:
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as res:
            raw = res.read(2 * 1024 * 1024)
            try:
                parsed = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                parsed = {}
            return res.status, parsed if isinstance(parsed, dict) else {}, ""
    except urllib.error.HTTPError as exc:
        try:
            parsed = json.loads(exc.read(1024 * 1024) or b"{}")
        except Exception:
            parsed = {}
        # Keep only provider error codes/messages; never echo request headers or bodies.
        message = ""
        if isinstance(parsed, dict):
            errors = parsed.get("errors")
            if isinstance(errors, list) and errors:
                message = str(errors[0].get("message") or errors[0].get("code") or "")[:160]
            elif parsed.get("message"):
                message = str(parsed["message"])[:160]
        return exc.code, parsed if isinstance(parsed, dict) else {}, message
    except Exception as exc:  # network / DNS / TLS
        return 0, {}, f"{type(exc).__name__}"


def _check_cloudflare(env: EnvFile, network: bool) -> tuple[bool, str]:
    token = env.get("CLOUDFLARE_API_TOKEN")
    if not token:
        return False, "MISSING"
    if not network:
        return True, "SET (offline)"

    headers = {"Authorization": f"Bearer {token}"}
    status, payload, message = _http_json(
        "https://api.cloudflare.com/client/v4/user/tokens/verify", headers=headers
    )
    if status == 200 and (payload.get("result") or {}).get("status") == "active":
        return True, "OK (user token active)"

    # Account-owned tokens are only verifiable on the account endpoint.
    account = env.get("CLOUDFLARE_ACCOUNT_ID")
    if account:
        status, payload, message = _http_json(
            f"https://api.cloudflare.com/client/v4/accounts/{account}/tokens/verify", headers=headers
        )
        if status == 200 and payload.get("success"):
            return True, "OK (account token active)"

    return False, f"FAIL (HTTP {status or 'err'}{' ' + message if message else ''})"


def _check_brevo(env: EnvFile, network: bool) -> tuple[bool, str]:
    key = env.get("BREVO_API_KEY")
    if not key:
        return False, "MISSING"
    if not network:
        return True, "SET (offline)"
    last = ""
    for attempt in range(2):
        status, _payload, message = _http_json(
            "https://api.brevo.com/v3/account", headers={"api-key": key}
        )
        if status == 200:
            return True, "OK (account reachable)"
        last = f"HTTP {status or 'err'}{' ' + message if message else ''}"
        if status and status < 500:
            break
        time.sleep(0.8 * (attempt + 1))
    return False, f"FAIL ({last})"


def _check_pages_project(env: EnvFile, project: str) -> tuple[bool, str]:
    token = env.get("CLOUDFLARE_API_TOKEN")
    account = env.get("CLOUDFLARE_ACCOUNT_ID")
    if not token or not account:
        return False, "MISSING credentials"
    status, payload, message = _http_json(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/pages/projects/{urllib.parse.quote(project)}",
        headers={"Authorization": f"Bearer {token}"},
    )
    if status == 200 and payload.get("success"):
        return True, "OK (project visible)"
    if status == 404:
        return False, "NOT FOUND in this account (sync will fail; use a Pages-scoped token)"
    return False, f"FAIL (HTTP {status or 'err'}{' ' + message if message else ''})"


def _has_pair(env: EnvFile, mode: str) -> tuple[bool, str]:
    client = env.get(f"PAYPAL_{mode.upper()}_CLIENT_ID")
    secret = env.get(f"PAYPAL_{mode.upper()}_SECRET")
    return (bool(client and secret), "SET" if client and secret else "MISSING")


def _check_paypal_oauth(env: EnvFile, mode: str) -> tuple[bool, str]:
    """PayPal OAuth needs form encoding, so it gets its own small request."""
    client = env.get(f"PAYPAL_{mode.upper()}_CLIENT_ID")
    secret = env.get(f"PAYPAL_{mode.upper()}_SECRET")
    if not client or not secret:
        return False, "MISSING"
    basic = base64.b64encode(f"{client}:{secret}".encode()).decode()
    host = "api-m.sandbox.paypal.com" if mode == "sandbox" else "api-m.paypal.com"
    req = urllib.request.Request(
        f"https://{host}/v1/oauth2/token",
        data=b"grant_type=client_credentials",
        headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            payload = json.loads(res.read(1024 * 1024) or b"{}")
        if res.status == 200 and payload.get("access_token"):
            return True, "OK (OAuth token acquired)"
        return False, "FAIL (no access_token)"
    except urllib.error.HTTPError as exc:
        return False, f"FAIL (HTTP {exc.code})"
    except Exception as exc:
        return False, f"FAIL ({type(exc).__name__})"


def _check_r2(env: EnvFile, network: bool) -> tuple[bool, str]:
    have = all(env.has(k) for k in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_ENDPOINT"))
    if not have:
        return False, "MISSING"
    if not network:
        return True, "SET (offline)"
    # Full S3 signing is not worth reimplementing; boto3 is available in the
    # factory venv, so use it when present and otherwise report SET.
    try:
        import boto3  # type: ignore
    except Exception:
        return True, "SET (boto3 not installed; skipped)"
    try:
        client = boto3.client(
            "s3",
            endpoint_url=env.get("R2_ENDPOINT"),
            aws_access_key_id=env.get("R2_ACCESS_KEY_ID"),
            aws_secret_access_key=env.get("R2_SECRET_ACCESS_KEY"),
            region_name="auto",
        )
        bucket = os.environ.get("R2_BUCKET_NAME", "datto-datasets")
        try:
            names = [b.get("Name") for b in client.list_buckets().get("Buckets", [])]
        except Exception:
            names = []
        if bucket in names:
            return True, "OK (bucket reachable)"
        if names:
            accessible = ", ".join(str(n) for n in names[:4])
            return True, f"OK (credentials valid; '{bucket}' NOT visible — accessible: {accessible})"
        try:
            client.head_bucket(Bucket=bucket)
            return True, "OK (bucket reachable)"
        except Exception as exc:
            code = ""
            try:
                code = str(getattr(exc, "response", {}).get("Error", {}).get("Code", ""))[:40]
            except Exception:
                pass
            return False, "FAIL" + (f" ({code})" if code else f" ({type(exc).__name__})")
    except Exception as exc:
        return False, f"FAIL ({type(exc).__name__})"


def run_check(env_path: Path, network: bool, as_json: bool) -> int:
    env = parse_env_file(env_path)
    if not env_path.exists():
        print(f"error: env file not found: {env_path}", file=sys.stderr)
        return 2

    checks = [
        ("Cloudflare API token", _check_cloudflare(env, network), True),
        ("Cloudflare account", (env.has("CLOUDFLARE_ACCOUNT_ID"), "SET" if env.has("CLOUDFLARE_ACCOUNT_ID") else "MISSING"), True),
        ("Pages project", _check_pages_project(env, DEFAULT_PROJECT) if network else (True, "SET (offline)"), False),
        ("R2 S3 credentials", _check_r2(env, network), True),
        ("PayPal sandbox OAuth", _check_paypal_oauth(env, "sandbox") if network else _has_pair(env, "sandbox"), True),
        ("PayPal live pair", _has_pair(env, "live"), False),
        ("Brevo API", _check_brevo(env, network), True),
        ("Brevo SMTP key", (env.has("BREVO_SMTP_KEY"), "SET" if env.has("BREVO_SMTP_KEY") else "MISSING"), False),
        ("Brevo sender email", (env.has("BREVO_FROM_EMAIL"), "SET" if env.has("BREVO_FROM_EMAIL") else "MISSING (email sending stays disabled)"), False),
    ]

    results = []
    failed_required = 0
    for name, (ok, detail), required in checks:
        results.append({"name": name, "ok": bool(ok), "detail": detail, "required": required})
        if required and not ok:
            failed_required += 1

    if as_json:
        print(
            json.dumps(
                {
                    "env_file": str(env_path),
                    "keys_found": sorted(env.values.keys()),
                    "checks": results,
                    "ok": failed_required == 0,
                },
                indent=2,
            )
        )
    else:
        print(f"env file: {env_path}")
        print(f"keys found: {len(env.values)} (values are never printed)\n")
        for item in results:
            mark = "OK " if item["ok"] else ("WARN" if not item["required"] else "FAIL")
            suffix = "" if item["required"] else "  [optional]"
            print(f"  [{mark}] {item['name']:24s} {item['detail']}{suffix}")
        print("\nRESULT:", "READY" if failed_required == 0 else f"{failed_required} required check(s) failed")
    return 0 if failed_required == 0 else 1


def _pages_env_payload(target: str, env: EnvFile) -> dict:
    if target == "preview":
        client_id = env.get("PAYPAL_SANDBOX_CLIENT_ID")
        secret = env.get("PAYPAL_SANDBOX_SECRET")
        mode = "sandbox"
    else:
        client_id = env.get("PAYPAL_LIVE_CLIENT_ID")
        secret = env.get("PAYPAL_LIVE_SECRET")
        mode = "live"
    brevo = env.get("BREVO_API_KEY")
    missing = [
        name
        for name, value in (
            (f"PAYPAL_{mode.upper()}_CLIENT_ID", client_id),
            (f"PAYPAL_{mode.upper()}_SECRET", secret),
            ("BREVO_API_KEY", brevo),
        )
        if not value
    ]
    if missing:
        raise SystemExit("error: missing required key(s): " + ", ".join(missing))

    env_vars = {
        "PAYPAL_CLIENT_ID": {"type": "secret_text", "value": client_id},
        "PAYPAL_SECRET": {"type": "secret_text", "value": secret},
        "PAYPAL_ENV": {"type": "plain_text", "value": mode},
        "PAYPAL_MODE": {"type": "plain_text", "value": mode},  # legacy fallback
        "BREVO_API_KEY": {"type": "secret_text", "value": brevo},
    }
    if env.get("BREVO_FROM_EMAIL"):
        env_vars["BREVO_FROM_EMAIL"] = {"type": "plain_text", "value": env.get("BREVO_FROM_EMAIL")}
    if env.get("BREVO_FROM_NAME"):
        env_vars["BREVO_FROM_NAME"] = {"type": "plain_text", "value": env.get("BREVO_FROM_NAME")}
    return {"deployment_configs": {target: {"env_vars": env_vars}}}


def run_sync(env_path: Path, target: str, project: str, dry_run: bool) -> int:
    env = parse_env_file(env_path)
    if not env_path.exists():
        print(f"error: env file not found: {env_path}", file=sys.stderr)
        return 2
    if not env.has("CLOUDFLARE_API_TOKEN") or not env.has("CLOUDFLARE_ACCOUNT_ID"):
        print("error: CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID are required.", file=sys.stderr)
        return 2

    payload = _pages_env_payload(target, env)
    keys = sorted(payload["deployment_configs"][target]["env_vars"].keys())
    print(f"target: {target}  project: {project}")
    print("keys:", ", ".join(keys))

    if dry_run:
        print("DRY RUN — nothing was sent to Cloudflare.")
        return 0

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{env.get('CLOUDFLARE_ACCOUNT_ID')}"
        f"/pages/projects/{urllib.parse.quote(project)}"
    )
    status, body, message = _http_json(
        url,
        method="PATCH",
        headers={"Authorization": f"Bearer {env.get('CLOUDFLARE_API_TOKEN')}"},
        body=payload,
    )
    if status != 200 or not body.get("success"):
        print(f"error: Cloudflare PATCH failed (HTTP {status or 'err'}{' ' + message if message else ''}).", file=sys.stderr)
        return 1

    # Read back: verify key presence only, never values.
    status, body, message = _http_json(
        url, headers={"Authorization": f"Bearer {env.get('CLOUDFLARE_API_TOKEN')}"}
    )
    if status != 200:
        print(f"error: could not read back the project (HTTP {status or 'err'}).", file=sys.stderr)
        return 1
    remote = (
        ((body.get("result") or {}).get("deployment_configs") or {}).get(target, {}).get("env_vars") or {}
    )
    missing = [k for k in keys if k not in remote]
    print("read-back:", "all keys present" if not missing else "MISSING " + ", ".join(missing))
    return 0 if not missing else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify and sync Datto infrastructure credentials without printing secrets.")
    ap.add_argument("--env-file", default="", help="path to important.env (default: project root)")
    ap.add_argument("--check", action="store_true", help="check key presence and provider connectivity")
    ap.add_argument("--sync-secrets", action="store_true", help="sync PayPal + Brevo secrets to Cloudflare Pages")
    ap.add_argument("--env", choices=("preview", "production"), default="preview")
    ap.add_argument("--project", default=DEFAULT_PROJECT)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--offline", action="store_true", help="presence checks only, no network")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    env_path = resolve_env_file(args.env_file)
    if args.sync_secrets:
        return run_sync(env_path, args.env, args.project, args.dry_run)
    return run_check(env_path, network=not args.offline, as_json=args.json)


if __name__ == "__main__":
    sys.exit(main())
