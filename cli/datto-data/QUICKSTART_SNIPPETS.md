# Quickstart snippets (for UI Redesign V2 — Step 3 "Unlock & Download" and Docs & Support)

Copy-paste blocks, in the order a buyer meets them. Nothing here contains a real grant.

## 1 — Install (always visible)

```bash
pip install datto-data
```

<small>Until it is on PyPI: `pip install -e path/to/datto-warehouse/cli/datto-data`</small>

## 2 — Pull with your grant (shown after payment)

```bash
datto pull web-ui-grounding-core --grant <YOUR_GRANT_ID>
```

Expected output:

```text
  · 53.8 MB
VERIFIED (SHA-256 match): ./web-ui-grounding-core.parquet (53.8 MB)
```

## 3 — Load it (three lines, no Datto code required)

```bash
python -c 'import pandas as pd; df = pd.read_parquet("web-ui-grounding-core.parquet"); print(df.shape)'
```

## Optional — browserless / CI usage

```bash
# grant from env, not from the command line
export DATTO_GRANT_ID=<YOUR_GRANT_ID>
datto pull all-access-pass --out ./data --with-companions
```

## Optional — validate before you train

```bash
datto validate web-ui-grounding-core.parquet --slug web-ui-grounding-core
```

```text
Validating ./web-ui-grounding-core.parquet (1,203 rows)
  [PASS] file_exists — ./web-ui-grounding-core.parquet
  [PASS] required_columns — all present
  [PASS] split_values — train/val/test only
  [PASS] sample_id_present — no nulls
  [PASS] annotations_parse — all rows parsed
  [PASS] bbox_1000_range — within [0, 1000]
  [PASS] point_1000_range — within [0, 1000]

RESULT: PASS
```

## Copy deck (for the page)

> **One command, verified.** `datto pull <pack> --grant <id>` streams the Parquet, checks the
> SHA-256 against the published manifest, and only then saves the file. If the bytes do not match,
> nothing is saved — you get an integrity error, not a corrupt dataset.
