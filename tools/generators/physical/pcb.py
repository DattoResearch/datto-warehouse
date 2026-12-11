"""026 — PCB hardware defect grounding.

Defect tiles: rltjr/pcb-defect-v2 (CC-BY-4.0), YOLO boxes over eight defect
classes. Clean hard negatives: deterministic Datto synthetic bare-PCB renders
(Datto-Original-Capture), because the defect corpus has no clean boards. The
mix is 85% defect / 15% clean.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Iterator

from huggingface_hub import HfApi

from factory_v2.qa_gate import _dhash, _hamming
from factory_v2.stream_packer import encode_webp

from .common import (
    ann,
    bbox_1000_from_yolo,
    clean_pcb_png,
    download_bytes,
    hf_url,
    meta_json,
    record,
)

SLUG = "026-pcb-hardware-defect-grounding"
REPO = "rltjr/pcb-defect-v2"
ATTRIBUTION = "rltjr/pcb-defect-v2 — CC-BY-4.0; tiled PCB inspection crops with YOLO defect boxes"
TASK = "Inspect this PCB. Detect every visible defect, return its box and class; if the board is clean, say clean."
KIND = "image"
DOMAIN = "industrial"

CLASSES = {
    0: "false_copper",
    1: "missing_hole",
    2: "mouse_bite",
    3: "open_circuit",
    4: "pinhole",
    5: "scratch",
    6: "short_circuit",
    7: "spur",
}
KEYWORDS = [
    ("missing-hole", "missing_hole"),
    ("mouse-bite", "mouse_bite"),
    ("open-circuit", "open_circuit"),
    ("short", "short_circuit"),
    ("spur", "spur"),
    ("pinhole", "pinhole"),
    ("scratch", "scratch"),
    ("false-copper", "false_copper"),
]


def _candidates(per_class: int = 150) -> list[str]:
    api = HfApi()
    files = [
        e.path
        for e in api.list_repo_tree(REPO, path_in_repo="images/train", repo_type="dataset", recursive=False)
        if getattr(e, "path", "").endswith(".jpg")
    ]
    picked: list[str] = []
    seen: set[str] = set()
    for keyword, _label in KEYWORDS:
        n = 0
        for path in files:
            name = path.rsplit("/", 1)[-1].lower()
            if keyword not in name or path in seen:
                continue
            picked.append(path)
            seen.add(path)
            n += 1
            if n >= per_class:
                break
    # Fill if keyword matching was too strict.
    for path in files:
        if len(picked) >= per_class * len(KEYWORDS):
            break
        if path not in seen:
            picked.append(path)
            seen.add(path)
    return picked


def _parse_label(text: str) -> list[tuple[int, list[int]]]:
    out = []
    for line in str(text or "").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        try:
            cid = int(float(parts[0]))
            cx, cy, bw, bh = (float(x) for x in parts[1:5])
        except ValueError:
            continue
        if cid not in CLASSES:
            continue
        out.append((cid, bbox_1000_from_yolo(cx, cy, bw, bh)))
    return out


def generate(limit: int = 0) -> Iterator[dict]:
    defect_needed = 1020
    clean_needed = 180
    if limit:
        defect_needed = limit
        clean_needed = 0
    candidates = _candidates(per_class=max(150, defect_needed // len(KEYWORDS) + 30))
    if limit:
        candidates = candidates[: max(limit * 4, 240)]
    items: list[dict] = []

    def fetch(path: str) -> dict | None:
        image_url = hf_url(REPO, path)
        label_path = path.replace("images/", "labels/", 1).rsplit(".", 1)[0] + ".txt"
        label_url = hf_url(REPO, label_path)
        raw = download_bytes(image_url, max_bytes=4 * 1024 * 1024)
        if not raw:
            return None
        label_raw = download_bytes(label_url, max_bytes=64 * 1024, allow_text=True)
        if not label_raw:
            return None
        boxes = _parse_label(label_raw.decode("utf-8", errors="replace"))
        if not boxes:
            return None
        anns = []
        for cid, box in boxes:
            label = CLASSES[cid]
            anns.append(ann(label, box, category="pcb_defect", instruction=f"Locate the {label.replace('_', ' ')} defect."))
        classes = sorted({CLASSES[cid] for cid, _ in boxes})
        stem = path.rsplit("/", 1)[-1].split(".rf.", 1)[0]
        webp, _, _ = encode_webp(raw)
        return {
            "raw": webp,
            "url": image_url,
            "anns": anns,
            "classes": classes,
            "stem": stem,
            "digest": _dhash(webp),
            "clean": False,
            "idx": 0,
        }

    executor = ThreadPoolExecutor(max_workers=8)
    futures = [executor.submit(fetch, path) for path in candidates]
    try:
        for future in as_completed(futures):
            item = future.result()
            if not item:
                continue
            item["idx"] = len(items) + 1
            items.append(item)
            if len(items) >= defect_needed:
                break
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
    for idx in range(1, clean_needed + 1):
        raw, _, _ = encode_webp(clean_pcb_png(26_000 + idx))
        box = [0, 0, 1000, 1000]
        items.append(
            {
                "raw": raw,
                "url": f"https://datto-warehouse.pages.dev/datasets/{SLUG}#clean-{idx:04d}",
                "anns": [ann("clean_board", box, category="board_state", instruction="Confirm the board is clean.")],
                "classes": [],
                "stem": f"clean-{idx:04d}",
                "digest": _dhash(raw),
                "clean": True,
                "idx": idx,
            }
        )

    # Union-find perceptual clusters: any pair with Hamming <= 5 shares a split,
    # so near-duplicate PCB tiles cannot leak across train/val/test.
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
        di = item["digest"]
        if di is None:
            continue
        for j in range(i):
            dj = items[j]["digest"]
            if dj is not None and _hamming(di, dj) <= 5:
                union(i, j)
    for i, item in enumerate(items):
        group = f"pcb-vis:{find(i)}"
        if item["clean"]:
            rec = record(
                slug=SLUG,
                sid=f"026_clean_{item['idx']:04d}",
                image_bytes=item["raw"],
                source_url=item["url"],
                license_name="Datto-Original-Capture",
                attribution="Datto synthetic clean bare-PCB render",
                caption="Clean bare PCB with seated components and intact traces; no annotated defect.",
                task="Inspect this PCB. If no defect is visible, answer clean and do not invent a defect.",
                annotations=item["anns"],
                group=group,
                kind=KIND,
                physical_domain=DOMAIN,
                sensor_reading_value=None,
                sensor_unit="",
                tolerance_pct=None,
                affordance_points=[],
                meta=meta_json(
                    source_dataset="Datto-Original-Capture",
                    source_license="Datto-Original-Capture",
                    is_synthetic=True,
                    annotation_source="deterministic_render",
                    defect_classes=[],
                    is_negative=True,
                    clean_board=True,
                    perceptual_group=group,
                ),
            )
            rec["image_webp"] = item["raw"]
            yield rec
        else:
            rec = record(
                slug=SLUG,
                sid=f"026_{item['idx']:05d}",
                image_bytes=item["raw"],
                source_url=item["url"],
                license_name="CC-BY-4.0",
                attribution=ATTRIBUTION,
                caption="PCB inspection crop with " + ", ".join(item["classes"]) + " defect(s).",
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
                    annotation_source="yolo_ground_truth",
                    defect_classes=item["classes"],
                    is_negative=False,
                    tile_group=item["stem"],
                    perceptual_group=group,
                ),
            )
            rec["image_webp"] = item["raw"]
            yield rec

