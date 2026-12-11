# datto-data

Pull, verify and validate [Datto Data Warehouse](https://datto-warehouse.pages.dev) packs from the terminal.

## Install

```bash
pip install datto-data                 # list / info / pull (stdlib only)
pip install "datto-data[validate]"     # + pyarrow for `datto validate`
```

Until it is on PyPI, install from the repo:

```bash
pip install -e "Web Design/datto-warehouse/cli/datto-data"
pip install -e "Web Design/datto-warehouse/cli/datto-data[validate]"
```

## 3 lines to a verified file

```bash
datto list                                              # 17 packs, rows/price/revision
datto info web-ui-grounding-core                        # manifest + SHA-256
datto pull web-ui-grounding-core --grant <GRANT_ID>     # streams, verifies SHA-256
```

`datto pull` writes `<slug>.parquet.part`, hashes every 8 MB chunk while it streams, then
renames atomically **only if** the SHA-256 matches the published manifest. On mismatch the
partial file is deleted and the exit code is non-zero.

## Commands

| command | what it does |
|---|---|
| `datto list [--json] [--task gui_grounding]` | table of slug / rows / annotations / price / revision / task |
| `datto info <slug> [--json]` | rows, annotations, size, revision, coordinate contract, license, sha256 |
| `datto pull <slug> --grant G [--out DIR] [--skip-verify] [--with-companions]` | verified download |
| `datto validate <file.parquet> [--slug S] [--manifest M] [--json]` | schema + coordinate contract check |

`--grant` can also come from `DATTO_GRANT_ID` (safer in CI than shell history):

```bash
export DATTO_GRANT_ID=…     # never commit this
datto pull chart-plot-visual-qa-core --out ./data
```

Point the client at a local server with `DATTO_BASE_URL=http://127.0.0.1:8788`.

## Exit codes

| code | meaning |
|---|---|
| 0 | success / validation passed |
| 1 | unknown slug, or validation failed |
| 2 | download, integrity or payment error |
| 3 | missing optional dependency (`pyarrow`) |

## What `validate` checks

- all 17 required columns exist,
- `split` ∈ {`train`, `val`, `test`},
- `sample_id` never empty,
- `annotations_json` parses row by row,
- every `bbox_1000` within `[0, 1000]` with `x1 ≤ x2`, `y1 ≤ y2`,
- every `point_1000` within `[0, 1000]`.

It stops annotating after 20,000 rows and says so.

## License

MIT for the CLI. The datasets themselves are licensed per pack — see each `README_SCHEMA.md`.
