import json, os, re

BASE = "https://datto-warehouse.pages.dev"
with open("data/datasets.json", "r", encoding="utf-8") as f:
    data = json.load(f)

datasets = data.get("datasets", [])
stats = data.get("stats", {})

org = {
    "@type": "Organization",
    "@id": f"{BASE}/#organization",
    "name": "Datto Data Warehouse",
    "url": f"{BASE}/",
    "logo": f"{BASE}/assets/favicon.svg",
}

ds_items = []
for ds in datasets:
    slug = ds.get("slug", "")
    title = ds.get("title", slug)
    desc = (ds.get("description") or ds.get("summary") or f"{title} Apache Parquet dataset.").strip()
    price = ds.get("price_usd")
    vert = ds.get("vertical") or ds.get("pillar") or "Computer Vision"
    url = f"{BASE}/dataset.html?slug={slug}"
    item = {
        "@type": "Dataset",
        "name": title,
        "description": desc,
        "url": url,
        "identifier": slug,
        "creator": {"@id": f"{BASE}/#organization"},
        "isAccessibleForFree": False,
        "keywords": [k for k in [vert, ds.get("pillar"), "Apache Parquet", "AI Training Dataset"] if k],
        "distribution": [
            {
                "@type": "DataDownload",
                "encodingFormat": "application/vnd.apache.parquet",
                "contentUrl": url,
            }
        ],
    }
    if ds.get("hf_sample_url"):
        item["sameAs"] = ds["hf_sample_url"]
    if price is not None:
        item["offers"] = {
            "@type": "Offer",
            "price": str(price),
            "priceCurrency": "USD",
            "availability": "https://schema.org/InStock",
            "url": f"{BASE}/checkout.html?slug={slug}",
        }
    ds_items.append(item)

graph = {
    "@context": "https://schema.org",
    "@graph": [
        org,
        {
            "@type": "DataCatalog",
            "@id": f"{BASE}/#catalog",
            "name": "Datto Data Warehouse Parquet Dataset Catalog",
            "description": "Production-grade Apache Parquet datasets for AI Agents, Visual Grounding, Document AI, Code/CLI, and Physical AI with instant Cloudflare R2 delivery.",
            "url": f"{BASE}/catalog.html",
            "publisher": {"@id": f"{BASE}/#organization"},
            "dataset": ds_items,
        },
    ],
}

payload = json.dumps(graph, ensure_ascii=False, separators=(",", ":"))
# Escape </script> just in case any description contains it
payload = payload.replace("</", "<\\/")

block = (
    "  <!-- DATTO:JSONLD:START -->\n"
    f'  <script type="application/ld+json">{payload}</script>\n'
    "  <!-- DATTO:JSONLD:END -->\n</head>"
)

updated = 0
for fname in ["index.html", "catalog.html"]:
    if not os.path.exists(fname):
        continue
    raw = open(fname, "r", encoding="utf-8").read()
    raw = re.sub(r"\n?\s*<!-- DATTO:JSONLD:START -->.*?<!-- DATTO:JSONLD:END -->\s*", "\n", raw, flags=re.S)
    if "</head>" in raw:
        raw = raw.replace("</head>", block, 1)
        with open(fname, "w", encoding="utf-8") as f:
            f.write(raw)
        updated += 1

# Also check if js/dataset-detail.js already sets document.title or ld+json
dd = open("js/dataset-detail.js", "r", encoding="utf-8").read() if os.path.exists("js/dataset-detail.js") else ""
dd_info = {"title": "document.title" in dd, "ld": "ld+json" in dd, "lines": len(dd.splitlines())}

# Verify JSON-LD parses cleanly back from index.html
idx = open("index.html", "r", encoding="utf-8").read()
m = re.search(r'<script type="application/ld\+json">(.*?)</script>', idx, re.S)
parsed = json.loads(m.group(1)) if m else {}
n_ds = len(parsed.get("@graph", [{}, {}])[1].get("dataset", []))
print(f"JSONLD_OK UPDATED={updated} DATASETS_IN_LD={n_ds} DD_JS={dd_info}")
