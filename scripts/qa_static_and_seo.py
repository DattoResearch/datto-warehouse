import glob, json, os, re, subprocess, sys, xml.etree.ElementTree as ET
from PIL import Image

errors = []
def check(cond, msg):
    if not cond:
        errors.append(msg)

# 1. datasets.json integrity
d = json.load(open("data/datasets.json", encoding="utf-8"))
datasets = d.get("datasets", [])
bundles = d.get("bundles", [])
check(len(datasets) == 26, f"Expected 26 datasets, got {len(datasets)}")
check(len(bundles) == 4, f"Expected 4 bundles, got {len(bundles)}")
total_rows = sum(int(str(x.get("rows_count", 0)).replace(",", "")) for x in datasets if str(x.get("rows_count", "")).replace(",", "").isdigit())
check(total_rows == 58601, f"Expected 58601 rows, got {total_rows}")
for ds in datasets:
    img = ds.get("preview_image", "")
    if img:
        check(os.path.exists(img.lstrip("/")), f"Missing preview_image: {img}")

# 2. sitemap.xml & feed.xml & llms.txt
sm_raw = open("sitemap.xml", encoding="utf-8").read()
sm_root = ET.parse("sitemap.xml").getroot()
check(len(sm_root) >= 39, f"Expected >=39 sitemap URLs, got {len(sm_root)}")
for ds in datasets:
    check(ds["slug"] in sm_raw, f"Slug missing in sitemap: {ds['slug']}")
for b in bundles:
    check(b["slug"] in sm_raw, f"Bundle missing in sitemap: {b['slug']}")

rss_items = ET.parse("feed.xml").getroot().find("channel").findall("item")
check(len(rss_items) == 26, f"Expected 26 RSS items, got {len(rss_items)}")

llms = open("llms.txt", encoding="utf-8").read()
check("58,601" in llms, "58,601 missing in llms.txt")
for ds in datasets:
    check(ds["slug"] in llms, f"Slug missing in llms.txt: {ds['slug']}")

# 3. OG card
check(os.path.exists("assets/og-card.png"), "Missing assets/og-card.png")
if os.path.exists("assets/og-card.png"):
    with Image.open("assets/og-card.png") as im:
        check(im.size == (1200, 630), f"OG card wrong size: {im.size}")

# 4. HTML pages: CSP safety, links, SEO, forbidden claims
htmls = sorted([f for f in os.listdir(".") if f.endswith(".html")])
check(len(htmls) == 10, f"Expected 10 HTML files, got {len(htmls)}")
for h in htmls:
    raw = open(h, encoding="utf-8").read()
    # Executable inline scripts (exclude src= and type="application/ld+json")
    for m in re.finditer(r"<script([^>]*)>", raw, re.I):
        attrs = m.group(1)
        if "src=" not in attrs and "application/ld+json" not in attrs:
            check(False, f"Executable inline script in {h}")
    check(len(re.findall(r"\bon[a-z]+\s*=", raw)) == 0, f"Inline event handler in {h}")
    check("og:image" in raw and "twitter:card" in raw, f"Missing OG/Twitter in {h}")
    if h == "404.html":
        check("noindex" in raw, "404.html missing noindex")
    else:
        check('rel="canonical"' in raw, f"Missing canonical in {h}")
    for p in re.findall(r'(?:src|href)="([^"]+)"', raw):
        if not p.startswith(("http", "mailto:", "#", "?", "data:", "/api/")):
            target = p.split("?")[0].split("#")[0].lstrip("/")
            check(os.path.exists(target), f"Broken asset {p} in {h}")
    if h != "terms.html":
        check(not re.search(r"\b(audited|guaranteed)\b", raw, re.I), f"Forbidden word in {h}")

# 5. JSON-LD check on index.html and catalog.html
for h in ["index.html", "catalog.html"]:
    raw = open(h, encoding="utf-8").read()
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S)
    check(bool(m), f"Missing JSON-LD in {h}")
    if m:
        parsed = json.loads(m.group(1))
        n = len(parsed.get("@graph", [{}, {}])[1].get("dataset", []))
        check(n == 26, f"Expected 26 JSON-LD datasets in {h}, got {n}")

# 6. Growth widgets on index.html
idx = open("index.html", encoding="utf-8").read()
for token in ["growth-bundles-cli", "custom-dataset-form", "copy-cli-btn", "pip install datto-data"]:
    check(token in idx, f"Missing growth widget token {token} in index.html")

# 7. Forbidden words in generated SEO files
for fpath in ["llms.txt", "feed.xml", "sitemap.xml"]:
    txt = open(fpath, encoding="utf-8").read()
    check(not re.search(r"\b(audited|guaranteed)\b", txt, re.I), f"Forbidden word in {fpath}")

# 8. JS syntax check on js/*.js and functions/**/*.js
for jf in sorted(glob.glob("js/*.js") + glob.glob("functions/**/*.js", recursive=True)):
    rc = subprocess.call(["node", "--check", jf], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    check(rc == 0, f"JS syntax fail: {jf}")

# 9. Wrangler invariant check
wr_diff = subprocess.check_output(["git", "diff", "wrangler.toml"]).decode().strip()
check(wr_diff == "", "wrangler.toml was modified!")

if errors:
    print(f"QA_FAIL COUNT={len(errors)} FIRST={errors[:3]}")
    sys.exit(1)
print(f"QA_PASS ALL_CHECKS_GREEN HTML={len(htmls)} DS={len(datasets)} BUNDLES={len(bundles)} ROWS={total_rows}")
