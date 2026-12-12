import json, os
from PIL import Image, ImageDraw, ImageFont

with open("data/datasets.json", "r", encoding="utf-8") as f:
    data = json.load(f)

datasets = data.get("datasets", [])
stats = data.get("stats", {})
total_rows = sum(
    int(str(d.get("rows_count", 0)).replace(",", ""))
    for d in datasets
    if str(d.get("rows_count", "")).replace(",", "").isdigit()
)
ann_obj = stats.get("annotated_objects", "633,820")

W, H = 1200, 630
img = Image.new("RGBA", (W, H), (11, 17, 32, 255))
draw = ImageDraw.Draw(img)

# Subtle dark architectural gradient + grid
for y in range(H):
    r = int(11 + (17 - 11) * (y / H))
    g = int(17 + (24 - 17) * (y / H))
    b = int(32 + (48 - 32) * (y / H))
    draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

for x in range(0, W, 60):
    draw.line([(x, 0), (x, H)], fill=(255, 255, 255, 10), width=1)
for y in range(0, H, 60):
    draw.line([(0, y), (W, y)], fill=(255, 255, 255, 10), width=1)

# Top accent stripe
draw.rectangle([0, 0, W, 6], fill=(14, 165, 233, 255))

# Composite hero artwork on right side if present
hero_path = "assets/datto-hero.png"
if os.path.exists(hero_path):
    try:
        hero = Image.open(hero_path).convert("RGBA")
        target_w, target_h = 420, 420
        hero.thumbnail((target_w, target_h), Image.Resampling.LANCZOS)
        hx = W - hero.width - 52
        hy = (H - hero.height) // 2 - 10
        # Subtle card backdrop
        draw.rounded_rectangle(
            [hx - 14, hy - 14, hx + hero.width + 14, hy + hero.height + 14],
            radius=24,
            fill=(15, 23, 42, 210),
            outline=(56, 189, 248, 90),
            width=2,
        )
        img.alpha_composite(hero, (hx, hy))
    except Exception:
        pass

def load_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

f_pill = load_font(16, bold=True)
f_title = load_font(54, bold=True)
f_sub = load_font(25, bold=False)
f_num = load_font(34, bold=True)
f_lbl = load_font(16, bold=False)
f_foot = load_font(18, bold=False)

lx = 64

# Badge pill
pill_text = "APACHE PARQUET  •  INSTANT CLOUDFLARE R2"
draw.rounded_rectangle([lx, 62, lx + 435, 98], radius=18, fill=(14, 165, 233, 35), outline=(56, 189, 248, 140), width=1)
draw.text((lx + 18, 70), pill_text, font=f_pill, fill=(125, 211, 252, 255))

# Main Title
draw.text((lx, 124), "Datto Data", font=f_title, fill=(248, 250, 252, 255))
draw.text((lx, 186), "Warehouse", font=f_title, fill=(56, 189, 248, 255))

# Subheadline
draw.text((lx, 268), "Production-Grade Datasets for AI Agents,", font=f_sub, fill=(203, 213, 225, 255))
draw.text((lx, 302), "Visual Grounding & Computer Vision", font=f_sub, fill=(203, 213, 225, 255))

# Verified Stat Cards
cards = [
    (str(len(datasets)), "Dataset Packs"),
    (f"{total_rows:,}", "Verified Rows"),
    (str(ann_obj), "Annotations"),
]
cy = 376
cw = 196
gap = 18
for i, (num, lbl) in enumerate(cards):
    cx = lx + i * (cw + gap)
    draw.rounded_rectangle([cx, cy, cx + cw, cy + 104], radius=16, fill=(30, 41, 59, 220), outline=(71, 85, 105, 180), width=1)
    draw.text((cx + 18, cy + 18), num, font=f_num, fill=(248, 250, 252, 255))
    draw.text((cx + 18, cy + 66), lbl, font=f_lbl, fill=(148, 163, 184, 255))

# Footer bar
draw.line([(lx, 530), (W - 64, 530)], fill=(51, 65, 85, 180), width=1)
draw.text((lx, 554), "PayPal & Solana USDC/USDT   •   20-Row Login-Free Preview   •   pip install datto-data", font=f_foot, fill=(148, 163, 184, 255))

os.makedirs("assets", exist_ok=True)
out_path = "assets/og-card.png"
img.convert("RGB").save(out_path, "PNG", optimize=True)
sz = os.path.getsize(out_path)
print(f"OG_CARD_OK PATH={out_path} SIZE={W}x{H} BYTES={sz}")
