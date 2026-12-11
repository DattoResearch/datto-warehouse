"""028 — dense retail shelf / logistics detection.

Source: shelfwise-by-form/SKUs_on_shelves_PL (CC-BY-4.0), real Polish store
shelves in COCO format. Images and the 223 MB annotation index are streamed
from the source ZIP; only selected images are decoded, one at a time.
"""

from __future__ import annotations

import json
import os
import tempfile
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Iterator

from factory_v2.qa_gate import _dhash, _hamming
from factory_v2.stream_packer import encode_webp

from .common import ann, bbox_1000_from_xywh, meta_json, record

SLUG = "028-retail-shelf-logistics-dense"
REPO = "shelfwise-by-form/SKUs_on_shelves_PL"
ZIP_NAME = "SKUs_on_shelves_PL.zip"
ANNOTATIONS = "annotations.json"
ATTRIBUTION = "ShelfWise SKUs_on_shelves_PL — CC-BY-4.0; Polish store shelf captures, COCO boxes"
TASK = "Detect every product on this retail shelf and return its box and SKU/category label."
KIND = "image"
DOMAIN = "logistics"
ZIP_URL = f"https://huggingface.co/datasets/{REPO}/resolve/main/{ZIP_NAME}"
ANN_URL = f"https://huggingface.co/datasets/{REPO}/resolve/main/{ANNOTATIONS}"


def _download_annotations() -> str:
    from remotezip import RemoteZip

    fd, path = tempfile.mkstemp(prefix="datto_shelf_ann_", suffix=".json")
    os.close(fd)
    with RemoteZip(ZIP_URL) as z:
        with z.open(ANNOTATIONS) as src, open(path, "wb") as out:
            while True:
                chunk = src.read(8 * 1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
    return path


def _scan(ann_path: str, limit: int) -> tuple[dict[int, dict], dict[int, list[dict]]]:
    import ijson

    categories: dict[int, str] = {}
    images: dict[int, dict] = {}
    with open(ann_path, "rb") as fh:
        for cat in ijson.items(fh, "categories.item"):
            categories[int(cat.get("id"))] = str(cat.get("name") or cat.get("id"))
    with open(ann_path, "rb") as fh:
        for img in ijson.items(fh, "images.item"):
            images[int(img["id"])] = {
                "file_name": str(img.get("file_name") or ""),
                "width": float(img.get("width") or 1),
                "height": float(img.get("height") or 1),
            }
    counts: dict[int, int] = defaultdict(int)
    with open(ann_path, "rb") as fh:
        for a in ijson.items(fh, "annotations.item"):
            iid = int(a.get("image_id") or 0)
            if iid in images:
                counts[iid] += 1
    # Prefer dense shelf images, but require enough variety.
    ranked = sorted(
        (iid for iid, n in counts.items() if iid in images and n >= 5 and images[iid]["file_name"]),
        key=lambda iid: (-counts[iid], iid),
    )
    selected = set(ranked[: max(limit or 1200, 1200)])
    anns: dict[int, list[dict]] = defaultdict(list)
    with open(ann_path, "rb") as fh:
        for a in ijson.items(fh, "annotations.item"):
            iid = int(a.get("image_id") or 0)
            if iid not in selected:
                continue
            bbox = a.get("bbox") or []
            if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                continue
            anns[iid].append(
                {
                    "category": categories.get(int(a.get("category_id") or 0), "product"),
                    "bbox": [float(x) for x in bbox],
                    "area": float(a.get("area") or 0),
                }
            )
    meta = {iid: images[iid] for iid in selected}
    return meta, anns


def generate(limit: int = 0) -> Iterator[dict]:
    from remotezip import RemoteZip

    ann_path = _download_annotations()
    try:
        images, anns = _scan(ann_path, limit)
    finally:
        try:
            os.unlink(ann_path)
        except OSError:
            pass
    wanted = sorted(images, key=lambda i: (-len(anns.get(i, [])), i))
    if limit:
        wanted = wanted[:limit]

    def fetch_chunk(chunk: list[int]) -> list[dict]:
        out = []
        with RemoteZip(ZIP_URL) as z:
            names = {i.filename for i in z.infolist()}
            for iid in chunk:
                meta = images[iid]
                name = meta["file_name"]
                if name not in names:
                    continue
                boxes = anns.get(iid, [])[:60]
                if not boxes:
                    continue
                try:
                    raw = z.read(name)
                except Exception:
                    continue
                try:
                    webp, _, _ = encode_webp(raw)
                except Exception:
                    continue
                anns_out = []
                for b in boxes:
                    box = bbox_1000_from_xywh(b["bbox"][0], b["bbox"][1], b["bbox"][2], b["bbox"][3], meta["width"], meta["height"])
                    label = str(b["category"])
                    anns_out.append(ann(label, box, category="retail_product", instruction=f"Locate product SKU {label}."))
                out.append(
                    {
                        "iid": iid,
                        "name": name,
                        "webp": webp,
                        "anns": anns_out,
                        "digest": _dhash(webp),
                    }
                )
        return out

    workers = 8 if len(wanted) >= 64 else 4
    chunks = [wanted[i::workers] for i in range(workers)]
    items: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for part in ex.map(fetch_chunk, chunks):
            items.extend(part)

    # Group visually near-identical shelf shots so they cannot leak across splits.
    parent = list(range(len(items)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i, item in enumerate(items):
        if item["digest"] is None:
            continue
        for j in range(i):
            if items[j]["digest"] is not None and _hamming(item["digest"], items[j]["digest"]) <= 5:
                union(i, j)

    for i, item in enumerate(items):
        group = f"shelf-vis:{find(i)}"
        rec = record(
            slug=SLUG,
            sid=f"028_{i + 1:05d}",
            image_bytes=item["webp"],
            source_url=f"https://huggingface.co/datasets/{REPO}/blob/main/{item['name']}",
            license_name="CC-BY-4.0",
            attribution=ATTRIBUTION,
            caption=f"Retail shelf with {len(item['anns'])} annotated SKU products.",
            task=TASK,
            annotations=item["anns"],
            group=group,
            kind=KIND,
            physical_domain=DOMAIN,
            sensor_reading_value=None,
            sensor_unit="",
            tolerance_pct=None,
            affordance_points=[],
            meta=meta_json(
                source_dataset=REPO,
                source_license="CC-BY-4.0",
                is_synthetic=False,
                annotation_source="coco_ground_truth",
                image_id=item["iid"],
                sku_count=len(item["anns"]),
                scene="retail_shelf",
                perceptual_group=group,
            ),
        )
        rec["image_webp"] = item["webp"]
        yield rec
