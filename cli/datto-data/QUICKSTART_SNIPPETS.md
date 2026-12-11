# Quickstart snippets (for UI Redesign V2 — Step 3 "Unlock & Download" and Docs & Support)

Copy-paste blocks, in the order a buyer meets them. Nothing here contains a real grant.

## 1 — Install (always visible)

```bash
pip install datto-data
```

```bash
# from source, until it is on PyPI
pip install -e "path/to/datto-warehouse/cli/datto-data[validate]"
```

## 2 — Pull & verify with your grant (shown after payment)

```bash
datto pull web-ui-grounding-core --grant "$DATTO_GRANT_ID"
```

Expected output (8 MB chunks, live percentage, atomic rename only after the hash matches):

```text
  · 53.8 / 53.8 MB (100%)
VERIFIED (SHA-256 match): ./web-ui-grounding-core.parquet (53.8 MB)
```

Prefer not to put the grant in shell history? Export it once:

```bash
export DATTO_GRANT_ID=<YOUR_GRANT_ID>
datto pull web-ui-grounding-core --out ./data --with-companions
```

## 3 — Load it (three lines, no Datto code required)

```python
import pandas as pd
df = pd.read_parquet("web-ui-grounding-core.parquet")
print(df.shape, df["split"].value_counts().to_dict())
```

Hugging Face `datasets` works too:

```python
from datasets import load_dataset
ds = load_dataset("parquet", data_files="web-ui-grounding-core.parquet", split="train")
print(ds[0]["caption"])
```

## Optional — validate before you train

```bash
datto validate web-ui-grounding-core.parquet --slug web-ui-grounding-core
```

```text
Validating ./web-ui-grounding-core.parquet (1,203 rows)
  [PASS] file_exists — ./web-ui-grounding-core.parquet
  [PASS] required_columns — all present
  [PASS] column_types — core types match
  [PASS] no_all_null_columns — no fully-null content column
  [PASS] split_values — train/val/test only
  [PASS] annotations_parse — all rows parsed
  [PASS] bbox_1000_range — within [0, 1000]
  [PASS] point_1000_range — within [0, 1000]
  [PASS] annotation_count_match — counts match annotations

RESULT: PASS
```

## Optional — verify a file you already have

```bash
datto verify-hash ./web-ui-grounding-core.parquet --slug web-ui-grounding-core
```

## Copy deck (for the page)

> **One command, verified.** `datto pull <pack> --grant <id>` streams the Parquet, checks the
> SHA-256 against the published manifest, and only then saves the file. If the bytes do not match,
> nothing is saved — you get an integrity error, not a corrupt dataset.
