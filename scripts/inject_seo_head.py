import html, os, re

BASE = "https://datto-warehouse.pages.dev"
OG_IMG = f"{BASE}/assets/og-card.png"
DEFAULT_DESC = "Production-grade Apache Parquet datasets for AI Agents, Visual Grounding, Document AI, Code/CLI, and Physical AI. Instant Cloudflare R2 delivery via PayPal and Solana."

pages = [
    "index.html", "catalog.html", "dataset.html", "checkout.html",
    "docs.html", "roadmap.html", "legal.html", "privacy.html",
    "terms.html", "404.html"
]

updated = 0
for fname in pages:
    if not os.path.exists(fname):
        continue
    raw = open(fname, "r", encoding="utf-8").read()

    # Strip previous managed block if re-running
    raw = re.sub(r"\n?\s*<!-- DATTO:SEO:START -->.*?<!-- DATTO:SEO:END -->\s*", "\n", raw, flags=re.S)

    tm = re.search(r"<title>(.*?)</title>", raw, re.S | re.I)
    title = html.unescape(tm.group(1).strip()) if tm else "Datto Data Warehouse"
    dm = re.search(r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', raw, re.S | re.I)
    desc = html.unescape(dm.group(1).strip()) if dm else DEFAULT_DESC

    t_esc = html.escape(title, quote=True)
    d_esc = html.escape(desc, quote=True)
    url = f"{BASE}/" if fname == "index.html" else f"{BASE}/{fname}"

    tags = ["  <!-- DATTO:SEO:START -->"]
    if fname == "404.html":
        tags.append('  <meta name="robots" content="noindex, follow">')
    else:
        tags.append(f'  <link rel="canonical" href="{url}">')
    tags.extend([
        f'  <link rel="alternate" type="application/rss+xml" title="Datto Data Warehouse Catalog Feed" href="{BASE}/feed.xml">',
        '  <meta property="og:type" content="website">',
        '  <meta property="og:site_name" content="Datto Data Warehouse">',
        f'  <meta property="og:title" content="{t_esc}">',
        f'  <meta property="og:description" content="{d_esc}">',
        f'  <meta property="og:url" content="{url}">',
        f'  <meta property="og:image" content="{OG_IMG}">',
        '  <meta property="og:image:width" content="1200">',
        '  <meta property="og:image:height" content="630">',
        '  <meta name="twitter:card" content="summary_large_image">',
        f'  <meta name="twitter:title" content="{t_esc}">',
        f'  <meta name="twitter:description" content="{d_esc}">',
        f'  <meta name="twitter:image" content="{OG_IMG}">',
        "  <!-- DATTO:SEO:END -->",
    ])
    block = "\n".join(tags) + "\n</head>"

    if "</head>" in raw:
        new_raw = raw.replace("</head>", block, 1)
        with open(fname, "w", encoding="utf-8") as f:
            f.write(new_raw)
        updated += 1

# Also check if qa_live.py checks inline script tags
qa_path = "/home/reganda-ro-valdora/Project Cashflow 2/datto-factory/qa_live.py"
qa_script_check = "NO_FILE"
if os.path.exists(qa_path):
    qt = open(qa_path, "r", encoding="utf-8", errors="ignore").read()
    qa_script_check = "HAS_LD" if "ld+json" in qt else ("CHECKS_SCRIPT" if "<script" in qt or "unsafe-inline" in qt else "NO_SCRIPT_CHECK")

print(f"SEO_HEAD_OK UPDATED={updated} QA_CHECK={qa_script_check}")
