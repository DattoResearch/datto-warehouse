"""argparse CLI for datto-data — no third-party dependencies required.

Exit codes
    0  success / verification passed
    1  validation failed, or SHA-256 mismatch
    2  not found, HTTP / payment / network error
    3  missing optional dependency (pyarrow)
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path

from . import __version__, config
from .client import DattoClient, DattoError, IntegrityError

EXIT_OK = config.EXIT_OK
EXIT_FAIL = config.EXIT_FAIL
EXIT_DOWNLOAD = config.EXIT_DOWNLOAD
EXIT_DEP = config.EXIT_DEP


def _print_table(rows: list[dict]) -> None:
    headers = ("SLUG", "ROWS", "ANNOTATIONS", "PRICE", "REVISION", "TASK_TYPE", "VERTICAL")
    table = [
        (
            str(r.get("slug", "")),
            f"{int(r.get('rows') or 0):,}",
            f"{int(r.get('annotations') or 0):,}",
            f"${int(float(r.get('price_usd') or 0))}",
            str(r.get("revision") or "—"),
            str(r.get("task_type") or "—"),
            str(r.get("vertical") or "—"),
        )
        for r in rows
    ]
    widths = [max(len(str(h)), *(len(row[i]) for row in table)) if table else len(h) for i, h in enumerate(headers)]
    print("  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)))
    print("  ".join("-" * w for w in widths))
    for row in table:
        print("  ".join(str(v).ljust(widths[i]) for i, v in enumerate(row)))


def _merge_catalog(client: DattoClient) -> tuple[list[dict], str]:
    """Merge the public catalog with the companion index.

    datasets.json carries titles/pillars; companions_index.json carries the
    revision and published row/annotation counts. Either one alone is enough.
    """
    index: list[dict] = []
    catalog: list[dict] = []
    index_error = catalog_error = None
    try:
        index = client.index()
    except DattoError as exc:
        index_error = exc
    try:
        catalog = client.catalog().get("datasets") or []
    except DattoError as exc:
        catalog_error = exc

    if index_error and catalog_error:
        raise DattoError(f"Could not load the public catalog: {catalog_error}")

    by_slug = {str(d.get("slug")): d for d in catalog if d.get("slug")}
    merged: list[dict] = []
    for entry in index:
        extra = by_slug.get(str(entry.get("slug")), {})
        row = {**extra, **entry}
        row["title"] = extra.get("title") or entry.get("title", "")
        row["price_usd"] = entry.get("price_usd", extra.get("price_usd", 0))
        row["task_type"] = entry.get("task_type") or extra.get("task_type") or "—"
        row["revision"] = entry.get("revision") or extra.get("revision")
        row["domain"] = extra.get("domain") or config.infer_domain(
            str(row.get("slug", "")), str(row.get("task_type", ""))
        )
        row["vertical"] = extra.get("vertical") or config.infer_vertical(
            str(row.get("slug", "")), str(row.get("task_type", ""))
        )
        merged.append(row)

    if catalog:
        known = {str(r.get("slug")) for r in merged}
        for extra in catalog:
            slug = str(extra.get("slug") or "")
            if not slug or slug in known:
                continue
            merged.append(
                {
                    **extra,
                    "rows": extra.get("rows_count") or 0,
                    "annotations": extra.get("annotated_count") or 0,
                    "revision": extra.get("revision"),
                    "task_type": extra.get("task_type") or "—",
                    "domain": extra.get("domain")
                    or config.infer_domain(slug, str(extra.get("task_type", ""))),
                    "vertical": extra.get("vertical")
                    or config.infer_vertical(slug, str(extra.get("task_type", ""))),
                }
            )

    return sorted(merged, key=lambda d: str(d.get("slug", ""))), client.base_url


def cmd_list(args) -> int:
    client = DattoClient()
    try:
        packs, base = _merge_catalog(client)
    except DattoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_DOWNLOAD

    if args.domain != "all":
        packs = [p for p in packs if p.get("domain") == args.domain]
    if getattr(args, "vertical", "all") != "all":
        packs = [p for p in packs if p.get("vertical") == args.vertical]
    if args.task:
        needle = args.task.lower()
        packs = [p for p in packs if needle in str(p.get("task_type", "")).lower()]

    if args.json:
        print(json.dumps(packs, indent=2))
        return EXIT_OK
    if not packs:
        print("No packs matched that filter.")
        return EXIT_OK
    _print_table(packs)
    print(f"\n{len(packs)} pack(s) · source: {base}/data/datasets.json + companions_index.json")
    return EXIT_OK


def cmd_info(args) -> int:
    client = DattoClient()
    slug = args.slug
    try:
        manifest = client.manifest(slug)
    except DattoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        try:
            slugs = [p["slug"] for p in client.index() if p.get("slug")]
            close = difflib.get_close_matches(slug, slugs, n=3, cutoff=0.5)
            if close:
                print("Did you mean: " + ", ".join(close), file=sys.stderr)
            else:
                print("Run `datto list` to see every available pack.", file=sys.stderr)
        except DattoError:
            pass
        return EXIT_DOWNLOAD

    if args.json:
        print(json.dumps(manifest, indent=2))
        return EXIT_OK

    splits = ", ".join(f"{k}={v:,}" for k, v in sorted((manifest.get("splits") or {}).items())) or "—"
    print(f"{manifest.get('title', slug)}")
    print(f"  slug        : {manifest.get('slug')}")
    print(f"  revision    : {manifest.get('revision')}")
    print(f"  rows        : {int(manifest.get('rows') or 0):,}")
    print(f"  annotations : {int(manifest.get('annotations') or 0):,}")
    print(f"  size        : {(manifest.get('bytes') or 0) / 1e6:,.1f} MB")
    print(f"  task        : {manifest.get('task_type')}")
    print(f"  coordinates : {manifest.get('coordinate_system')}")
    print(f"  regions     : {manifest.get('region_annotations')}")
    print(f"  license     : {manifest.get('license_summary')}")
    print(f"  splits      : {splits}")
    print(f"  sha256      : {manifest.get('sha256')}")
    print(f"  sample      : {(manifest.get('sample') or {}).get('hf_repo', '—')}")
    print(f"  columns     : {len(manifest.get('columns') or [])}")
    return EXIT_OK


def cmd_bundles(args) -> int:
    client = DattoClient()
    try:
        catalog = client.catalog()
    except DattoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_DOWNLOAD
    prices = {str(d.get("slug")): float(d.get("price_usd") or 0) for d in catalog.get("datasets") or []}
    bundles = catalog.get("bundles") or []
    if not bundles and catalog.get("all_access_pass"):
        bundles = [{"slug": "all-access-pass", **(catalog.get("all_access_pass") or {})}]
    rows = []
    for b in bundles:
        included = [s for s in (b.get("included_slugs") or []) if s in prices]
        value = sum(prices.get(s, 0) for s in included)
        price = float(b.get("price_usd") or 0)
        rows.append(
            {
                "slug": b.get("slug"),
                "title": b.get("title"),
                "price_usd": price,
                "pack_count": len(included),
                "catalog_value_usd": round(value, 2),
                "savings_usd": round(max(0.0, value - price), 2),
                "status": b.get("status", "live"),
            }
        )
    if args.json:
        print(json.dumps(rows, indent=2))
        return EXIT_OK
    print(f"{'BUNDLE':32s} {'PACKS':>5s} {'PRICE':>7s} {'VALUE':>8s} {'SAVE':>8s}  STATUS")
    print("-" * 76)
    for row in rows:
        print(f"{str(row['slug']):32s} {row['pack_count']:5d} ${row['price_usd']:6.0f} ${row['catalog_value_usd']:7.0f} ${row['savings_usd']:7.0f}  {row['status']}")
    print(f"\n{len(rows)} bundle(s) · server-side prices")
    return EXIT_OK


def cmd_pull(args) -> int:
    client = DattoClient()
    grant = args.grant or os.environ.get(config.ENV_GRANT, "")
    out_dir = Path(args.out or ".")
    if getattr(args, "bundle", ""):
        if args.slug:
            print("error: pass either a slug or --bundle, not both.", file=sys.stderr)
            return EXIT_DOWNLOAD
        bundle_slug = "all-access-pass" if args.bundle == "all-access-vault" else args.bundle
        try:
            catalog = client.catalog()
            bundle = next((b for b in (catalog.get("bundles") or []) if b.get("slug") == bundle_slug), None)
            if not bundle:
                print(f"error: unknown bundle '{args.bundle}'.", file=sys.stderr)
                return EXIT_DOWNLOAD
            slugs = list(bundle.get("included_slugs") or [])
        except DattoError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_DOWNLOAD
        if not slugs:
            print("error: bundle has no included slugs.", file=sys.stderr)
            return EXIT_DOWNLOAD
    else:
        if not args.slug:
            print("error: pass a slug or --bundle <bundle-slug>.", file=sys.stderr)
            return EXIT_DOWNLOAD
        slugs = [args.slug]

    failures = 0
    integrity_failures = 0
    for slug in slugs:
        target = out_dir / f"{slug}.parquet"
        if target.exists() and not args.skip_verify:
            expected = client.expected_sha256(slug)
            if expected:
                actual, _ = client.stream_sha256(target)
                if actual == expected:
                    print(f"= {slug}: already present and SHA-256 matches; skipped")
                    continue
        print(f"\n→ {slug}")
        try:
            path = client.download(
                slug,
                grant,
                out_dir,
                skip_verify=args.skip_verify,
                with_companions=args.with_companions,
                progress=lambda *a, **k: print(*a, **k),
            )
        except IntegrityError as exc:
            print(f"\nINTEGRITY ERROR: {exc}", file=sys.stderr)
            failures += 1
            integrity_failures += 1
            continue
        except DattoError as exc:
            print(f"\nerror: {exc}", file=sys.stderr)
            failures += 1
            continue
        size = path.stat().st_size / 1e6
        status = "UNVERIFIED (--skip-verify)" if args.skip_verify else "VERIFIED (SHA-256 match)"
        print(f"\n{status}: {path} ({size:,.1f} MB)")

    if failures:
        print(f"\n{failures} of {len(slugs)} file(s) failed.", file=sys.stderr)
        return EXIT_FAIL if integrity_failures else EXIT_DOWNLOAD
    if len(slugs) > 1:
        print(f"\nBundle complete: {len(slugs)} pack(s) in {out_dir}")
    return EXIT_OK


def cmd_validate(args) -> int:
    from .validator import MissingDependency, validate_file

    manifest = None
    try:
        if args.manifest:
            manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        elif args.slug:
            manifest = DattoClient().manifest(args.slug)
    except (DattoError, OSError, json.JSONDecodeError) as exc:
        print(f"error: could not load manifest: {exc}", file=sys.stderr)
        return EXIT_DOWNLOAD

    try:
        report = validate_file(args.file, manifest, strict=args.strict)
    except MissingDependency as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_DEP
    except Exception as exc:  # unreadable / not a parquet file
        print(f"error: could not read {args.file}: {type(exc).__name__}", file=sys.stderr)
        return EXIT_FAIL

    if args.json:
        print(json.dumps(report.as_dict(), indent=2))
        return EXIT_OK if report.ok else EXIT_FAIL

    print(f"Validating {report.path} ({report.rows:,} rows)" + (" — strict" if report.strict else ""))
    for rule in report.rules:
        print(f"  [{'PASS' if rule.ok else 'FAIL'}] {rule.rule}" + (f" — {rule.detail}" if rule.detail else ""))
    if report.truncated:
        print("  note: row checks stopped at 20,000 rows (use --strict to scan everything)")
    print("\nRESULT:", "PASS" if report.ok else "FAIL")
    return EXIT_OK if report.ok else EXIT_FAIL


def cmd_verify_hash(args) -> int:
    expected = (args.expected or "").strip().lower()
    if not expected and args.slug:
        try:
            expected = (DattoClient().manifest(args.slug).get("sha256") or "").strip().lower()
        except DattoError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return EXIT_DOWNLOAD
    if not expected:
        print("error: pass --expected <sha256> or --slug <slug>.", file=sys.stderr)
        return EXIT_DOWNLOAD
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        print("error: expected hash must be 64 hexadecimal characters.", file=sys.stderr)
        return EXIT_DOWNLOAD

    path = Path(args.file)
    if not path.exists():
        print(f"error: file not found: {path}", file=sys.stderr)
        return EXIT_FAIL
    actual, size = DattoClient.stream_sha256(path)
    ok = actual == expected
    if args.json:
        print(json.dumps({"path": str(path), "bytes": size, "expected": expected, "actual": actual, "ok": ok}, indent=2))
    else:
        print(f"{path} ({size / 1e6:,.1f} MB)")
        print(f"  expected: {expected}")
        print(f"  actual  : {actual}")
        print("\nRESULT:", "MATCH" if ok else "MISMATCH")
    return EXIT_OK if ok else EXIT_FAIL


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="datto", description="Pull, verify and validate Datto Data Warehouse packs.")
    ap.add_argument("--version", action="version", version=f"datto-data {__version__}")
    ap.add_argument("--base-url", default="", help="override DATTO_BASE_URL for this invocation")
    sub = ap.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list every pack with rows, price and revision")
    p_list.add_argument("--json", action="store_true")
    p_list.add_argument("--task", default="", help="filter by task type substring (gui_grounding, chart_qa, …)")
    p_list.add_argument("--domain", choices=("digital", "physical", "all"), default="all")
    p_list.add_argument("--vertical", choices=("digital-agents", "code-cli", "document-ai", "physical-ai", "all"), default="all")
    p_list.set_defaults(func=cmd_list)

    p_info = sub.add_parser("info", help="show the manifest of one pack")
    p_info.add_argument("slug")
    p_info.add_argument("--json", action="store_true")
    p_info.set_defaults(func=cmd_info)

    p_pull = sub.add_parser("pull", help="download a purchased pack and verify its SHA-256")
    p_pull.add_argument("slug", nargs="?", default="")
    p_pull.add_argument("--bundle", default="", help="pull every live pack in a bundle (all-access-vault, bundle-digital-agents, …)")
    p_pull.add_argument("--grant", default="", help="grant id from checkout (or set DATTO_GRANT_ID)")
    p_pull.add_argument("--out", default=".", help="output directory (default: current)")
    p_pull.add_argument("--skip-verify", action="store_true", help="do not compare against the published hash")
    p_pull.add_argument("--with-companions", action="store_true", help="also save schema card, loader and checksums")
    p_pull.set_defaults(func=cmd_pull)

    p_bundles = sub.add_parser("bundles", help="list active vertical bundles and their savings")
    p_bundles.add_argument("--json", action="store_true")
    p_bundles.set_defaults(func=cmd_bundles)

    p_val = sub.add_parser("validate", help="check a local Parquet against the Datto schema contract")
    p_val.add_argument("file")
    p_val.add_argument("--slug", default="", help="fetch that pack's manifest for the column list")
    p_val.add_argument("--manifest", default="", help="path to a local manifest.json")
    p_val.add_argument("--strict", action="store_true", help="scan every row and enforce uniqueness + split coverage")
    p_val.add_argument("--json", action="store_true")
    p_val.set_defaults(func=cmd_validate)

    p_hash = sub.add_parser("verify-hash", help="stream-hash a local Parquet and compare it")
    p_hash.add_argument("file")
    p_hash.add_argument("--expected", default="", help="expected SHA-256 (64 hex chars)")
    p_hash.add_argument("--slug", default="", help="use the official hash of this pack")
    p_hash.add_argument("--json", action="store_true")
    p_hash.set_defaults(func=cmd_verify_hash)
    return ap


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:  # argparse already printed usage
        return int(exc.code or 0)
    if getattr(args, "base_url", ""):
        os.environ[config.ENV_BASE_URL] = args.base_url
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("\naborted", file=sys.stderr)
        return EXIT_DOWNLOAD


if __name__ == "__main__":
    sys.exit(main())
