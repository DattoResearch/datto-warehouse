"""Shared helpers for the Physical AI generator pipeline.

Everything here is stdlib + Pillow at import time. Source adapters download one
image at a time into memory, never into a repository directory.
"""

from __future__ import annotations

import hashlib
import io
import json
import random
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

UA = "DattoResearchWorker/1.0 (+https://datto-warehouse.pages.dev)"
MAX_IMAGE_BYTES = 25 * 1024 * 1024
HF = "https://huggingface.co/datasets/{repo}/resolve/main/{path}"


def hf_url(repo: str, path: str) -> str:
    return HF.format(repo=repo, path=urllib.parse.quote(path, safe="/"))


def download_bytes(url: str, *, max_bytes: int = MAX_IMAGE_BYTES, retries: int = 3, allow_text: bool = False) -> bytes | None:
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*"})
            with urllib.request.urlopen(req, timeout=45) as res:
                ctype = (res.headers.get("Content-Type") or "").lower()
                if ctype and not (
                    ctype.startswith("image/")
                    or "octet-stream" in ctype
                    or (allow_text and ("text/" in ctype or "json" in ctype))
                ):
                    return None
                data = res.read(max_bytes + 1)
                if len(data) > max_bytes:
                    return None
                return data
        except Exception as exc:  # noqa: BLE001 - caller records skips
            last = exc
            time.sleep(1.5 * (attempt + 1))
    return None


def split_for(group: str) -> str:
    bucket = int(hashlib.sha1(str(group).encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    if bucket < 0.8:
        return "train"
    if bucket < 0.9:
        return "val"
    return "test"


def bbox_1000_from_xywh(x: float, y: float, w: float, h: float, width: float, height: float) -> list[int]:
    x1 = max(0.0, min(1.0, x / width)) * 1000
    y1 = max(0.0, min(1.0, y / height)) * 1000
    x2 = max(0.0, min(1.0, (x + w) / width)) * 1000
    y2 = max(0.0, min(1.0, (y + h) / height)) * 1000
    bx1, by1, bx2, by2 = int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2))
    # Tiny retail boxes can collapse to zero width after 0-1000 quantization.
    # Keep every box non-degenerate and inside the contract.
    if bx2 <= bx1:
        if bx1 < 1000:
            bx2 = bx1 + 1
        else:
            bx1, bx2 = 999, 1000
    if by2 <= by1:
        if by1 < 1000:
            by2 = by1 + 1
        else:
            by1, by2 = 999, 1000
    return [bx1, by1, bx2, by2]


def bbox_1000_from_yolo(cx: float, cy: float, bw: float, bh: float) -> list[int]:
    x1 = max(0.0, min(1.0, cx - bw / 2)) * 1000
    y1 = max(0.0, min(1.0, cy - bh / 2)) * 1000
    x2 = max(0.0, min(1.0, cx + bw / 2)) * 1000
    y2 = max(0.0, min(1.0, cy + bh / 2)) * 1000
    return [int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2))]


def point_from_bbox(box: list[int]) -> list[int]:
    return [int(round((box[0] + box[2]) / 2)), int(round((box[1] + box[3]) / 2))]


def ann(label: str, box: list[int], *, category: str = "", instruction: str = "", point: list[int] | None = None, **extra: Any) -> dict:
    out = {
        "label": label,
        "category": category or label,
        "bbox_1000": box,
        "point_1000": point or point_from_bbox(box),
        "instruction": instruction or f"Locate {label}.",
    }
    out.update({k: v for k, v in extra.items() if v is not None})
    return out


def meta_json(**values: Any) -> dict:
    return {k: v for k, v in values.items() if v is not None}


def resize_long_edge(raw: bytes, max_edge: int = 1024) -> tuple[bytes, int, int]:
    """Small helper for augmentation; the packer still performs the final WebP."""
    from PIL import Image

    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    scale = min(1.0, max_edge / max(w, h))
    if scale < 1.0:
        im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue(), im.width, im.height


def glare_variant(raw: bytes, seed: int = 0) -> bytes:
    from PIL import Image, ImageDraw

    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    rnd = random.Random(seed)
    cx, cy = int(w * rnd.uniform(0.25, 0.75)), int(h * rnd.uniform(0.2, 0.7))
    rx, ry = int(w * rnd.uniform(0.18, 0.35)), int(h * rnd.uniform(0.12, 0.3))
    draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 255, 245, 130))
    im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def off_variant(raw: bytes) -> bytes:
    from PIL import Image, ImageEnhance

    im = Image.open(io.BytesIO(raw)).convert("RGB")
    im = ImageEnhance.Brightness(im).enhance(0.12)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def clean_pcb_png(seed: int, size: int = 640) -> bytes:
    """Deterministic clean bare-PCB render used as a hard negative.

    This is an original Datto synthetic capture, not a scraped photo. The
    defect source tiles are separately licensed CC-BY-4.0.
    """
    from PIL import Image, ImageDraw

    rnd = random.Random(seed)
    im = Image.new("RGB", (size, size), (10, 72, 48))
    d = ImageDraw.Draw(im)
    # board edge and mounting holes
    d.rectangle((8, 8, size - 9, size - 9), outline=(210, 180, 70), width=4)
    for x, y in ((28, 28), (size - 28, 28), (28, size - 28), (size - 28, size - 28)):
        d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(235, 215, 130), outline=(80, 55, 20), width=2)
    # copper traces: Manhattan-ish paths
    for _ in range(34):
        x = rnd.randint(50, size - 50)
        y = rnd.randint(50, size - 50)
        pts = [(x, y)]
        for _ in range(rnd.randint(2, 5)):
            if rnd.random() < 0.5:
                x = rnd.randint(40, size - 40)
            else:
                y = rnd.randint(40, size - 40)
            pts.append((x, y))
        d.line(pts, fill=(190, 145, 55), width=rnd.choice((2, 3, 4)))
        d.line(pts, fill=(225, 185, 85), width=1)
    # pads / vias
    for _ in range(90):
        x, y = rnd.randint(30, size - 30), rnd.randint(30, size - 30)
        r = rnd.choice((3, 4, 5))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(225, 190, 95), outline=(80, 55, 15))
        d.ellipse((x - 1, y - 1, x + 1, y + 1), fill=(8, 40, 28))
    # IC packages with pins, all seated
    for _ in range(rnd.randint(5, 9)):
        w, h = rnd.randint(45, 110), rnd.randint(30, 75)
        x, y = rnd.randint(40, size - w - 40), rnd.randint(40, size - h - 40)
        d.rectangle((x, y, x + w, y + h), fill=(30, 30, 34), outline=(5, 5, 8), width=2)
        pin = 4
        for px in range(x + 6, x + w - 2, 8):
            d.rectangle((px, y - pin, px + 4, y), fill=(210, 210, 200))
            d.rectangle((px, y + h, px + 4, y + h + pin), fill=(210, 210, 200))
    # silkscreen labels
    d.text((18, size - 30), f"DATTO-CLEAN-{seed:04d}", fill=(235, 235, 220))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def record(
    *,
    slug: str,
    sid: str,
    image_bytes: bytes,
    source_url: str,
    license_name: str,
    attribution: str,
    caption: str,
    task: str,
    annotations: list[dict] | None = None,
    group: str = "",
    kind: str = "image",
    physical_domain: str = "",
    sensor_reading_value: float | None = None,
    sensor_unit: str = "",
    tolerance_pct: float | None = None,
    affordance_points: list[list[int]] | None = None,
    capture_source_license: str | None = None,
    meta: dict | None = None,
) -> dict:
    return {
        "sample_id": sid,
        "image_bytes": image_bytes,
        "source_url": source_url,
        "license": license_name,
        "attribution": attribution,
        "caption": caption,
        "task": task,
        "annotations": annotations or [],
        "split": split_for(group or sid),
        "kind": kind,
        "physical_domain": physical_domain,
        "sensor_reading_value": sensor_reading_value,
        "sensor_unit": sensor_unit,
        "tolerance_pct": tolerance_pct,
        "affordance_points_1000": affordance_points or [],
        "capture_source_license": capture_source_license or license_name,
        "meta": meta or {},
    }
