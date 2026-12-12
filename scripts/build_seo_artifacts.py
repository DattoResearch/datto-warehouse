import json, os, xml.etree.ElementTree as ET
from datetime import datetime, timezone

BASE = "https://datto-warehouse.pages.dev"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
PUBDATE = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")

with open("data/datasets.json", "r", encoding="utf-8") as f:
    data = json.load(f)

datasets = data.get("datasets", [])
bundles = data.get("bundles", [])
all_access = data.get("all_access_pass", {})
stats = data.get("stats", {})

# 1. Build sitemap.xml
urlset = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
def add_url(loc, priority="0.8", changefreq="weekly"):
    u = ET.SubElement(urlset, "url")
    ET.SubElement(u, "loc").text = loc
    ET.SubElement(u, "lastmod").text = TODAY
    ET.SubElement(u, "changefreq").text = changefreq
    ET.SubElement(u, "priority").text = priority

core_pages = [
    (BASE + "/", "1.0", "weekly"),
    (BASE + "/catalog.html", "0.95", "weekly"),
    (BASE + "/docs.html", "0.85", "weekly"),
    (BASE + "/roadmap.html", "0.75", "weekly"),
    (BASE + "/legal.html", "0.4", "monthly"),
    (BASE + "/privacy.html", "0.4", "monthly"),
    (BASE + "/terms.html", "0.4", "monthly"),
    (BASE + "/llms.txt", "0.7", "weekly"),
    (BASE + "/feed.xml", "0.7", "weekly"),
]
for loc, pr, cf in core_pages:
    add_url(loc, pr, cf)

seen = set()
for ds in datasets:
    slug = ds.get("slug", "")
    if slug and slug not in seen:
        seen.add(slug)
        add_url(f"{BASE}/dataset.html?slug={slug}", "0.9", "weekly")

for b in bundles:
    slug = b.get("slug", "")
    if slug and slug not in seen:
        seen.add(slug)
        add_url(f"{BASE}/checkout.html?slug={slug}", "0.85", "weekly")

aa_slug = all_access.get("slug", "")
if aa_slug and aa_slug not in seen:
    add_url(f"{BASE}/checkout.html?slug={aa_slug}", "0.9", "weekly")

ET.indent(urlset, space="  ")
ET.ElementTree(urlset).write("sitemap.xml", encoding="utf-8", xml_declaration=True)

# 2. Build feed.xml (RSS 2.0)
rss = ET.Element("rss", version="2.0")
ch = ET.SubElement(rss, "channel")
ET.SubElement(ch, "title").text = "Datto Data Warehouse — Parquet Datasets for AI Agents & Computer Vision"
ET.SubElement(ch, "link").text = BASE + "/"
ET.SubElement(ch, "description").text = "Production-ready Apache Parquet datasets for Visual Grounding, AI Agents, Document AI, Code/CLI, and Physical AI with instant Cloudflare R2 delivery."
ET.SubElement(ch, "language").text = "en-us"
ET.SubElement(ch, "lastBuildDate").text = PUBDATE

for ds in datasets:
    it = ET.SubElement(ch, "item")
    slug = ds.get("slug", "")
    title = ds.get("title", slug)
    price = ds.get("price_usd", "")
    link = f"{BASE}/dataset.html?slug={slug}"
    ET.SubElement(it, "title").text = f"{title} (${price} USD)"
    ET.SubElement(it, "link").text = link
    ET.SubElement(it, "guid").text = link
    ET.SubElement(it, "pubDate").text = PUBDATE
    ET.SubElement(it, "category").text = str(ds.get("vertical") or ds.get("pillar") or "Datasets")
    summary = (ds.get("summary") or ds.get("description") or "").strip()
    rows = ds.get("rows_count", "")
    ann = ds.get("annotated_count", "")
    ET.SubElement(it, "description").text = f"{summary} | Rows: {rows} | Annotations: {ann} | Format: Apache Parquet | Instant Cloudflare R2 Delivery."

ET.indent(rss, space="  ")
ET.ElementTree(rss).write("feed.xml", encoding="utf-8", xml_declaration=True)

# 3. Build llms.txt
total_rows = sum(
    int(str(d.get("rows_count", 0)).replace(",", ""))
    for d in datasets
    if str(d.get("rows_count", "")).replace(",", "").isdigit()
)
ann_obj = stats.get("annotated_objects", "633,820")
coord_sys = stats.get("coordinate_system", "0-1000")
lic_sum = stats.get("license_summary", "Commercial-friendly")

lines = [
    "# Datto Data Warehouse",
    "",
    "> Production-grade Apache Parquet datasets for AI Agents, Visual Grounding, Document AI, Code/CLI, and Physical AI. Instant private delivery via Cloudflare R2 with PayPal and Solana USDC/USDT checkout.",
    "",
    "## Key Facts",
    f"- Website: {BASE}/",
    f"- Catalog: {BASE}/catalog.html",
    f"- Docs & Python CLI: {BASE}/docs.html (`pip install datto-data`)",
    f"- RSS Feed: {BASE}/feed.xml",
    f"- Dataset Packs: {len(datasets)}",
    f"- Total Rows: {total_rows:,}",
    f"- Annotated Objects: {ann_obj}",
    f"- Coordinate System: {coord_sys}",
    f"- Licenses: {lic_sum}",
    "- Companion Files: manifest.json, checksums.json, README_SCHEMA.md, load_sample.py, 20-row login-free preview per pack",
    "- Policy: All Sales Final (Strict No-Refund) backed by Direct Remediation for schema or data anomalies.",
    "",
    "## Bundles & All-Access",
]
if all_access:
    aa_title = all_access.get("title", "All-Access Pass")
    aa_price = all_access.get("price_usd", "")
    aa_n = len(all_access.get("included_slugs", []))
    lines.append(f"- [{aa_title}]({BASE}/checkout.html?slug={aa_slug}): ${aa_price} USD — includes all {aa_n} dataset packs.")

for b in bundles:
    bslug = b.get("slug", "")
    if not bslug or bslug == aa_slug:
        continue
    btitle = b.get("title", bslug)
    bprice = b.get("price_usd", "")
    bn = len(b.get("included_slugs", []))
    bvert = ", ".join(b.get("verticals", []))
    lines.append(f"- [{btitle}]({BASE}/checkout.html?slug={bslug}): ${bprice} USD — {bn} packs ({bvert}).")

lines.append("")
lines.append("## Dataset Packs")
for ds in datasets:
    slug = ds.get("slug", "")
    title = ds.get("title", slug)
    price = ds.get("price_usd", "")
    rows = ds.get("rows_count", "")
    ann = ds.get("annotated_count", "")
    vert = ds.get("vertical") or ds.get("pillar") or ""
    summ = (ds.get("summary") or "").strip()
    lines.append(f"- [{title}]({BASE}/dataset.html?slug={slug}): ${price} USD | {rows} rows | {ann} annotations | {vert} — {summ}")

with open("llms.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")

sm_count = len(ET.parse("sitemap.xml").getroot())
rss_count = len(ET.parse("feed.xml").getroot().find("channel").findall("item"))
llms_sz = os.path.getsize("llms.txt")
print(f"SEO_OK SITEMAP_URLS={sm_count} RSS_ITEMS={rss_count} LLMS_BYTES={llms_sz} TOTAL_ROWS={total_rows}")
