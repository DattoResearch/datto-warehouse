# datto-data

Pull, verify and validate [Datto Data Warehouse](https://datto-warehouse.pages.dev) packs from the terminal.

## Install

```bash
pip install datto-data                 # list / info / pull / verify-hash (stdlib only)
pip install "datto-data[validate]"     # + pyarrow + pandas for `datto validate`
```

Until it is on PyPI, install from the repo (or straight from GitHub):

```bash
pip install -e "Web Design/datto-warehouse/cli/datto-data"
pip install -e "Web Design/datto-warehouse/cli/datto-data[validate]"

# or, once the repo is public
pip install "datto-data[validate] @ git+https://github.com/<org>/datto-warehouse#subdirectory=cli/datto-data"
```

## 3 lines to a verified file

```bash
datto list                                              # 17 packs, rows/price/revision
datto info web-ui-grounding-core                        # manifest + SHA-256
datto pull web-ui-grounding-core --grant <GRANT_ID>     # streams, verifies SHA-256
```

`datto pull` writes `<slug>.parquet.part`, hashes every 8 MB chunk while it streams, then
renames atomically **only if** the SHA-256 matches the published manifest. On mismatch the
partial file is deleted and the exit code is `1`.

## Commands

| command | what it does |
|---|---|
| `datto list [--json] [--task TYPE] [--domain digital\|physical\|all]` | table of slug / rows / annotations / price / revision / task type |
| `datto info <slug> [--json]` | rows, annotations, size, revision, coordinate contract, license, sha256 |
| `datto pull <slug> --grant G [--out DIR] [--skip-verify] [--with-companions]` | verified download |
| `datto validate <file.parquet> [--slug S] [--manifest M] [--strict] [--json]` | schema + coordinate contract check |
| `datto verify-hash <file.parquet> --expected <sha256>` (or `--slug S`) | fast streaming hash check |

`--grant` can also come from `DATTO_GRANT_ID` (safer in CI than shell history):

```bash
export DATTO_GRANT_ID=…     # never commit this
datto pull chart-plot-visual-qa-core --out ./data
```

Point the client at a local server with `DATTO_BASE_URL=http://127.0.0.1:8788`
(or one invocation with `--base-url`). Transient `429/5xx` responses are retried twice with
backoff; `4xx` errors fail immediately.

## Exit codes

| code | meaning |
|---|---|
| 0 | success / validation passed / hash match |
| 1 | validation failed, or SHA-256 mismatch |
| 2 | unknown slug, HTTP / payment / network error |
| 3 | missing optional dependency (`pyarrow`) |

## What `validate` checks

- all 17 required columns exist (a manifest may add extension-profile columns),
- core Arrow types match (`string`, `binary`, `int32`),
- no required content column is entirely null,
- `split` ∈ {`train`, `val`, `test`},
- `sample_id` never empty,
- `annotations_json` parses row by row and `annotation_count` matches its length,
- every `bbox_1000` within `[0, 1000]` with `x1 ≤ x2`, `y1 ≤ y2`,
- every `point_1000` within `[0, 1000]`.

It samples up to 20,000 rows and says so. `--strict` scans every row and adds
`unique_sample_id`, `unique_image_sha256`, and 80/10/10 `split_coverage` (for packs of 100+ rows).

If `pyarrow` is missing, `datto validate` prints a friendly install hint and exits `3` — never a
raw stack trace.

## License

MIT for the CLI. The datasets themselves are licensed per pack — see each `README_SCHEMA.md`.
