#!/usr/bin/env python3
"""Medical Lab & Prescription Document OCR (Synthetic, Non-PII) (medical-lab-prescription-document-ocr) — revision 2026-W50.

Reads the 100-row public sample, verifies it parses, and shows what the annotations look like.
    pip install pandas pyarrow pillow
    python medical-lab-prescription-document-ocr.load_sample.py
"""

import io
import json

import pandas as pd
from PIL import Image

HF_URL = (
    "https://huggingface.co/datasets/DattoResearch/016-medical-lab-prescription-document-ocr-sample/resolve/main/"
    "sample-train.parquet"
)

df = pd.read_parquet(HF_URL)
print(f"{len(df)} sample rows · splits: {df['split'].value_counts().to_dict()}")
print(f"columns: {', '.join(df.columns)}")

row = df.iloc[0]
print(f"\nsample_id : {row['sample_id']}")
print(f"caption   : {row.get('caption', '')[:100]}")
print(f"image     : {Image.open(io.BytesIO(row['image_webp'])).size}")

anns = json.loads(row.get("annotations_json") or "[]")
print(f"annotations: {len(anns)}")
for a in anns[:3]:
    print(f"  - {a.get('label')!r} bbox={a.get('bbox_1000')} point={a.get('point_1000')}")

# Full pack (after purchase): pass a local path or a signed URL instead of HF_URL.
# df = pd.read_parquet("/path/to/medical-lab-prescription-document-ocr.parquet")
