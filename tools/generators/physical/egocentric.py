"""027 — egocentric affordance keyframes.

Source: builddotai/Egocentric-10K-Evaluation (Apache-2.0), real head-mounted
factory footage. The evaluation Parquet carries `hand_count` (Gemini-2.5 label);
the hand boxes and interaction points are pre-labeled with MediaPipe Hands and
declared as model pre-labels, not human ground truth.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Iterator

from .common import ann, meta_json, record

SLUG = "027-egocentric-affordance-keyframes"
PARQUET = "datasets/builddotai/Egocentric-10K-Evaluation/egocentric_10k.parquet"
SOURCE = "https://huggingface.co/datasets/builddotai/Egocentric-10K-Evaluation"
ATTRIBUTION = "Build AI Egocentric-10K Evaluation — Apache-2.0; MediaPipe hand pre-labels"
TASK = "Locate the camera wearer's hand and the point where it interacts with the scene. Return boxes and interaction points."
KIND = "image"
DOMAIN = "robotics"


def _video_group(frame_id: str) -> str:
    text = str(frame_id or "")
    # Frame ids look like "<worker>/<video>/<frame>" or "<video>_<frame>".
    if "/" in text:
        return "/".join(text.split("/")[:2])
    if "_" in text:
        return text.rsplit("_", 1)[0]
    return text


def generate(limit: int = 0) -> Iterator[dict]:
    try:
        import mediapipe as mp
        import numpy as np
        from PIL import Image
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision
    except Exception as exc:  # pragma: no cover - only on unsupported Python
        raise SystemExit(
            "027 needs mediapipe + numpy + pillow. On Colab: pip install mediapipe numpy pillow; "
            f"local fallback: uv run --python 3.11 --with mediapipe --with numpy --with pillow ... ({exc})"
        )
    from huggingface_hub import HfFileSystem
    import pyarrow.parquet as pq

    import tempfile
    import urllib.request

    model_path = Path(tempfile.gettempdir()) / "datto_hand_landmarker.task"
    if not model_path.exists():
        req = urllib.request.Request(
            "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
            headers={"User-Agent": "DattoResearchWorker/1.0"},
        )
        with urllib.request.urlopen(req, timeout=90) as res:
            model_path.write_bytes(res.read())
    base_options = mp_python.BaseOptions(model_asset_path=str(model_path))
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        num_hands=2,
        running_mode=vision.RunningMode.IMAGE,
        min_hand_detection_confidence=0.35,
    )
    detector = vision.HandLandmarker.create_from_options(options)
    fs = HfFileSystem()
    emitted = 0
    try:
        with fs.open(PARQUET, "rb") as handle:
            pf = pq.ParquetFile(handle)
            for batch in pf.iter_batches(
                batch_size=64,
                columns=["frame_id", "image", "source_dataset", "hand_count", "active_labor"],
            ):
                data = batch.to_pydict()
                for i, frame_id in enumerate(data["frame_id"]):
                    if limit and emitted >= limit:
                        return
                    if emitted >= 1200:
                        return
                    image = data["image"][i] or {}
                    raw = image.get("bytes") if isinstance(image, dict) else None
                    if not raw:
                        continue
                    try:
                        pil = Image.open(io.BytesIO(raw)).convert("RGB")
                    except Exception:
                        continue
                    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(pil))
                    result = detector.detect(mp_image)
                    if not result.hand_landmarks:
                        continue
                    anns = []
                    points = []
                    for hand in result.hand_landmarks:
                        xs = [lm.x for lm in hand]
                        ys = [lm.y for lm in hand]
                        x1, x2 = max(0.0, min(xs)), min(1.0, max(xs))
                        y1, y2 = max(0.0, min(ys)), min(1.0, max(ys))
                        pad_x, pad_y = (x2 - x1) * 0.08, (y2 - y1) * 0.08
                        box = [
                            int(round(max(0.0, x1 - pad_x) * 1000)),
                            int(round(max(0.0, y1 - pad_y) * 1000)),
                            int(round(min(1.0, x2 + pad_x) * 1000)),
                            int(round(min(1.0, y2 + pad_y) * 1000)),
                        ]
                        tip = hand[8]
                        point = [int(round(max(0.0, min(1.0, tip.x)) * 1000)), int(round(max(0.0, min(1.0, tip.y)) * 1000))]
                        points.append(point)
                        anns.append(
                            ann(
                                "hand",
                                box,
                                category="interaction_hand",
                                instruction="Locate the camera wearer's hand; the point marks the index fingertip.",
                                point=point,
                            )
                        )
                    if not anns:
                        continue
                    emitted += 1
                    group = _video_group(frame_id)
                    yield record(
                        slug=SLUG,
                        sid=f"027_{emitted:05d}",
                        image_bytes=raw,
                        source_url=f"{SOURCE}#frame={frame_id}",
                        license_name="Apache-2.0",
                        attribution=ATTRIBUTION,
                        caption=f"Egocentric factory keyframe with {len(anns)} visible hand(s); activity label: {data['active_labor'][i] or 'unknown'}.",
                        task=TASK,
                        annotations=anns,
                        group=f"ego10k:{group}",
                        kind=KIND,
                        physical_domain=DOMAIN,
                        sensor_reading_value=None,
                        sensor_unit="",
                        tolerance_pct=None,
                        affordance_points=points,
                        meta=meta_json(
                            source_dataset="builddotai/Egocentric-10K-Evaluation",
                            source_license="Apache-2.0",
                            is_synthetic=False,
                            annotation_source="mediapipe_hand_landmarker_v1",
                            hand_count_label=int(data["hand_count"][i] or 0),
                            detected_hands=len(anns),
                            active_labor=data["active_labor"][i],
                            frame_id=frame_id,
                        ),
                    )
    finally:
        detector.close()
