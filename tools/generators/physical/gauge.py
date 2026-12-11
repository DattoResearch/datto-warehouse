"""025 — industrial panel / gauge reading.

Source: goodcoffee/Meter_Reading (Apache-2.0). The dataset card carries the
license; the per-image JSON carries `synth_dial_value`, `needle_bbox`,
`casing_bbox`, `face_bbox`, and VQA answer strings. Images are rendered
instrument captures, not scraped photos; every row declares `is_synthetic`.
"""

from __future__ import annotations

import json
import re
import urllib.request
from typing import Iterator

from .common import (
    ann,
    bbox_1000_from_xywh,
    download_bytes,
    glare_variant,
    hf_url,
    meta_json,
    off_variant,
    point_from_bbox,
    record,
)

SLUG = "025-industrial-panel-gauge-reading"
REPO = "goodcoffee/Meter_Reading"
VQA = "train__vqa_dataset.json"
ATTRIBUTION = "goodcoffee/Meter_Reading — Apache-2.0; synthetic instrument renders with simulator ground truth"
TASK = "Read this industrial gauge. Return the numeric value with its unit; if the gauge is off or unreadable, say so."
KIND = "image"
DOMAIN = "industrial"


def _load_json(url: str) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": "DattoResearchWorker/1.0"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return json.loads(res.read().decode("utf-8"))


def _number(text: str | None) -> float | None:
    match = re.search(r"-?\d+(?:\.\d+)?", str(text or ""))
    return float(match.group(0)) if match else None


def _range(text: str | None) -> tuple[float | None, float | None]:
    nums = re.findall(r"-?\d+(?:\.\d+)?", str(text or ""))
    if len(nums) < 2:
        return None, None
    return float(nums[0]), float(nums[1])


def _annotations(item: dict, *, with_needle: bool = True) -> list[dict]:
    w = float(item.get("width") or 1024)
    h = float(item.get("height") or 1024)
    out: list[dict] = []
    for key, label in (("face_bbox", "gauge_face"), ("casing_bbox", "gauge_casing"), ("needle_bbox", "needle")):
        if key == "needle_bbox" and not with_needle:
            continue
        box = item.get(key)
        if not isinstance(box, (list, tuple)) or len(box) != 4:
            continue
        bb = bbox_1000_from_xywh(float(box[0]), float(box[1]), float(box[2]), float(box[3]), w, h)
        out.append(ann(label, bb, category="instrument_part", instruction=f"Locate the {label.replace('_', ' ')}."))
    return out


def generate(limit: int = 0) -> Iterator[dict]:
    rows = _load_json(hf_url(REPO, VQA))
    if limit:
        rows = rows[:limit]
    for idx, item in enumerate(rows, 1):
        image_name = str(item.get("file_name") or "")
        if not image_name:
            continue
        url = hf_url(REPO, image_name)
        raw = download_bytes(url, max_bytes=8 * 1024 * 1024)
        if not raw:
            continue
        value = _number(item.get("measurement_answer"))
        lo, hi = _range(item.get("range_answer"))
        need = _annotations(item, with_needle=True)
        if not need:
            continue
        point = point_from_bbox(need[-1]["bbox_1000"])
        base_meta = meta_json(
            source_dataset=REPO,
            source_license="Apache-2.0",
            is_synthetic=True,
            annotation_source="simulator_ground_truth",
            reading_status="ok",
            range_min=lo,
            range_max=hi,
            source_image_id=item.get("image_id"),
            variant="base",
        )
        yield record(
            slug=SLUG,
            sid=f"025_{idx:05d}",
            image_bytes=raw,
            source_url=url,
            license_name="Apache-2.0",
            attribution=ATTRIBUTION,
            caption=f"Industrial gauge reading {value:g} (range {lo:g}–{hi:g})." if value is not None and lo is not None else "Industrial gauge face.",
            task=TASK,
            annotations=need,
            group=f"{REPO}:{item.get('image_id') or image_name}",
            kind=KIND,
            physical_domain=DOMAIN,
            sensor_reading_value=value,
            sensor_unit="unitless",
            tolerance_pct=0.5,
            affordance_points=[point],
            meta=base_meta,
        )

        # Edge-case hard negatives: glare keeps the reading; off removes it.
        if not limit and idx % 9 == 0:
            yield record(
                slug=SLUG,
                sid=f"025_{idx:05d}_glare",
                image_bytes=glare_variant(raw, seed=idx),
                source_url=url + "#variant=glare",
                license_name="Apache-2.0",
                attribution=ATTRIBUTION,
                caption=f"Industrial gauge under glare; true reading {value:g}." if value is not None else "Industrial gauge under glare.",
                task="Read the gauge under glare; return the value or mark it unreadable.",
                annotations=_annotations(item),
                group=f"{REPO}:{item.get('image_id') or image_name}",
                kind=KIND,
                physical_domain=DOMAIN,
                sensor_reading_value=value,
                sensor_unit="unitless",
                tolerance_pct=0.5,
                affordance_points=[point],
                meta={**base_meta, "reading_status": "glare", "variant": "glare"},
            )
        if not limit and idx % 9 == 4:
            yield record(
                slug=SLUG,
                sid=f"025_{idx:05d}_off",
                image_bytes=off_variant(raw),
                source_url=url + "#variant=off",
                license_name="Apache-2.0",
                attribution=ATTRIBUTION,
                caption="Industrial gauge is off; no active reading is visible.",
                task="Determine whether the gauge has an active reading. If it is off, say off and do not invent a value.",
                annotations=_annotations(item, with_needle=False),
                group=f"{REPO}:{item.get('image_id') or image_name}",
                kind=KIND,
                physical_domain=DOMAIN,
                sensor_reading_value=None,
                sensor_unit="unitless",
                tolerance_pct=0.5,
                affordance_points=[],
                meta={**base_meta, "reading_status": "off", "variant": "off", "has_active_reading": False},
            )
