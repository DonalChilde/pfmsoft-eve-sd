# EVE Static Data

`eve-sd` provides a command-line workflow and Python API for working
with the EVE Online Static Data Export (SDE).

The CLI entrypoint is `eve-sd`.

```bash
eve-sd --help
```

## Rewrite CLI (in progress)

The current CLI supports remote discovery, complete release downloads, and
creating and updating a local database:

```bash
eve-sd remote tenants
eve-sd remote releases --tenant tranquility
eve-sd remote release --release latest
eve-sd download --to ./sde --release latest
eve-sd db init --db ./sde.db --tenant tranquility
eve-sd db import --db ./sde.db --from ./sde/<release>
eve-sd db sync --db ./sde.db
eve-sd db freshness --db ./sde.db
eve-sd db releases --db ./sde.db
eve-sd db release --db ./sde.db [--release <id>]
eve-sd db datasets --db ./sde.db [--release <id>]
eve-sd db schema --db ./sde.db --dataset types [--release <id>]
eve-sd db count --db ./sde.db --dataset types [--release <id>]
eve-sd db get --db ./sde.db --dataset types --key 587 [--release <id>]
eve-sd db records --db ./sde.db --dataset types [--limit 100] [--offset 0]
eve-sd db rollback --db ./sde.db --release <id>
eve-sd db retain --db ./sde.db --current <id> --oldest <id> [--apply]
```

Commands write JSON to stdout and errors or download progress to stderr.
JSON is indented two spaces by default; use `--indent 0` for a single line or a
negative value such as `--indent -1` for compact output.
Use `--quiet` (or `-q`) with `download` to suppress progress.
`db sync` emits only its JSON change report and no download progress.
`db init` creates missing parent directories but refuses an existing path;
other `db` commands require an existing database. `download` creates missing
output-root parent directories and refuses to replace an existing directory
for the selected release.
Query commands default to the current release; `--release` selects another
retained release. `db get` parses `--key` using the dataset's key type and
treats a missing record as an error. `db records` emits `[key, record]` pairs.
`db freshness` reports differences as data and does not modify the database.
`db rollback` activates an intact retained release without deleting history.
`db retain` uses an inclusive release range and previews changes by default;
pass `--apply` to make the selected release current and delete releases outside
the range. Upstream retention may make removed historical snapshots impossible
to recover.

To embed the commands in another Typer application, import
`pfmsoft.eve_sd.cli.app` and add it with `add_typer`. The host application is
responsible for configuring logging and providing an `EveSDSettings` instance
in its context object under `SETTINGS_KEY`:

```python
import typer

from pfmsoft.eve_sd.cli import app as eve_sd_app
from pfmsoft.eve_sd.settings import SETTINGS_KEY, get_settings

app = typer.Typer()

@app.callback()
def configure(ctx: typer.Context) -> None:
    ctx.ensure_object(dict)[SETTINGS_KEY] = get_settings()

app.add_typer(eve_sd_app, name="eve-sd")
```

The reusable app does not configure logging or initialize settings itself.

The archive-based CLI examples in the following sections describe the legacy
implementation and are not available in the rewrite CLI.

## What This App Does

Core capabilities:

- Fetch SDE metadata and changelogs from the official endpoint.
- Download SDE archives by build number and variant (`yaml` or `jsonl`).
- Unpack SDE archives into local directories.
- Build a local SQLite database from unpacked SDE files.
- Browse records in the SQLite database from the CLI.
- Generate schema reports from dataset files or an existing database.
- Convert SDE files between formats for downstream tooling.
- Access data programmatically through a typed Python query API.

## Typical Workflow

Most users follow this sequence:

1. Fetch the latest build information.
2. Download an archive.
3. Unpack the archive.
4. Build a SQLite database.
5. Query data from the CLI or Python.

### 1. Fetch Latest Build Info

```bash
eve-sd fetch latest
```

Optional: write output to disk.

```bash
eve-sd fetch latest --to ./metadata --file-name latest_sde_info.json
```

### 2. Download an SDE Archive

Download the latest YAML variant:

```bash
eve-sd fetch sde --to ./downloads --variant yaml
```

Download a specific build:

```bash
eve-sd fetch sde --to ./downloads --variant jsonl --build-number 3419624
```

### 3. Unpack the Archive

```bash
eve-sd unpack --from ./downloads/eve-online-static-data-3419624-yaml.zip --to ./sde
```

By default, unpack uses a build-number subdirectory, for example
`./sde/3419624`.

### 4. Create a Database from Unpacked Data

```bash
eve-sd db create --from ./sde/3419624 --to ./db --file-name sde_3419624.db
```

Defaults:

- If `--file-name` is omitted, a name based on build and variant is generated.
- If `--serialization-format` is omitted, the app chooses:
  - `json` for JSONL source data
  - `msgpack` for YAML source data

JSONL sources support `json` and `msgpack`; YAML sources support `msgpack` only.
Existing databases using `pickle` or `yaml` must be rebuilt from the source SDE.

### 5. Browse the Database in the CLI

List datasets with record counts and key types:

```bash
eve-sd db browse --from ./db/sde_3419624.db
```

Browse a dataset page:

```bash
eve-sd db browse --from ./db/sde_3419624.db --dataset types --page-size 5 --page 1
```

Fetch specific records:

```bash
eve-sd db browse --from ./db/sde_3419624.db --dataset types --record-key 34 --record-key 35
```

Browse output is YAML. If binary values, sets or tuples are encountered, a
warning is printed to stderr: YAML output converts them to strings or lists.

## Changelog Commands

Fetch data changelog:

```bash
eve-sd fetch data-changes --build-number 3419624
```

Fetch schema changelog:

```bash
eve-sd fetch schema-changes --build-number 3419624
```

Both commands can print to stdout or write to disk using `--to` and optional
`--file-name`.

## Schema Reports

Generate a schema report directly from unpacked files:

```bash
eve-sd schema report files --from ./sde/3419624 --stdout-format markdown
```

Generate a schema report from an existing database:

```bash
eve-sd schema report db --from ./db/sde_3419624.db --stdout-format json
```

Write report files to a directory:

```bash
eve-sd schema report files --from ./sde/3419624 --to ./reports --overwrite
```

## Format Conversion Commands

Convert YAML datasets to JSON:

```bash
eve-sd export yaml-to-json --from ./sde/3419624 --to ./json
```

Convert JSONL datasets to JSON with dictionary output keyed by `_key`:

```bash
eve-sd export jsonl-to-json --from ./sde/3419624 --to ./json
```

Use list output when needed:

```bash
eve-sd export jsonl-to-json --from ./sde/3419624 --to ./json --container list
```

## Programmatic API Usage

### Release-aware database API

The rewrite-era API imports complete release downloads, reuses unchanged data
content, and supports current or historical release queries:

```python
from pathlib import Path

from pfmsoft.eve_sd import SdeClient, SdeDatabase

with SdeClient() as client:
    release_dir = client.download_release(
        Path("./sde"),
        release="20261201T110701Z",
    )
    with SdeDatabase.create(Path("./sde.db"), tenant=client.tenant) as database:
        database.import_release(release_dir)
        print(database.get_release().release_id)
        print(database.list_datasets())
        print(database.get_record("types", 34))
        print(database.get_records("types", limit=10))

        older_release = database.list_releases()[-1].release_id
        database.rollback(release=older_release)
```

`get_release`, `list_datasets`, `get_schema`, `count`, `get_record`, and
`get_records` accept a `release=` selector for retained historical snapshots.
Rollback validates the target snapshot before making it current and preserves
release history.

Preview a retained release range before applying it:

```python
preview = database.retain_release_range(
    current="20261202T110648Z",
    oldest="20261201T110701Z",
)
print(preview.retained_release_ids)
print(preview.removed_release_ids)
print(preview.dataset_content_count, preview.schema_count)

database.retain_release_range(
    current="20261202T110648Z",
    oldest="20261201T110701Z",
    dry_run=False,
)
```

The inclusive range keeps every release from `oldest` through `current` and
sets `current` as the active release. Releases outside that range are removed.
Dataset content or schemas are collected only when no retained release
references them, so unchanged datasets remain available even if their content
was first imported before `oldest`. Previews are the default.

Legacy API pattern: create the SQLite database with the CLI first, then use the
Python API to query it.

### API Example: create_read_write_connection + DatasetDbQuery

```python
from pathlib import Path

from eve_static_data.db.helpers import create_read_write_connection
from eve_static_data.db.query import DatasetDbQuery

db_path = Path("./db/sde_3419624.db").resolve()

with create_read_write_connection(str(db_path)) as connection:
    query = DatasetDbQuery(connection)

    # Inspect metadata and dataset catalog
    print("SDE metadata:", query.sde_metadata)
    print("Dataset count:", len(query.dataset_key_types))

    # Query one dataset (adjust name as needed for your DB)
    dataset_name = "types"
    record_count = query.dataset_record_count(dataset_name)
    print(f"{dataset_name} record count:", record_count)

    # Read first 10 records from an integer-keyed dataset
    for record_key, record in query.get_int_records_page(
        dataset_name,
        limit=10,
        offset=0,
    ):
        print(record_key, record)
```

If you need a mapping instead of an iterator of `(key, record)` tuples:

```python
records = query.as_dict(query.get_int_records_page("types", limit=100, offset=0))
print(len(records))
```

## Common Notes

- `DatasetDbQuery` validates dataset existence and key type before querying.
- Record-key type (`int` or `str`) is tracked per dataset in the DB metadata.
- Some commands emit rich progress/status messages unless `--quiet` is used.

## Installation

PyPI deployment is not enabled yet. Install from github with `uv`, or work from a
local source checkout.

### Install with `uv`

Run the CLI directly from the repository without installing it globally:

```bash
uvx --from git+https://github.com/DonalChilde/eve-sd@main eve-sd --help
```

Install the command into your `uv` tool path:

```bash
uv tool install --from git+https://github.com/DonalChilde/eve-sd@main eve-sd
eve-sd --help
```

### Install from Source

```bash
git clone https://github.com/DonalChilde/eve-sd.git
cd eve-sd
uv sync
source .venv/bin/activate
eve-sd --help
```

You can also run the project directly through `uv` without activating the
virtual environment:

```bash
uv run eve-sd --help
```

## Useful Utility Commands

Show version:

```bash
eve-sd version
```

Show effective runtime settings:

```bash
eve-sd settings
```

Show the in-app documentation:

```bash
eve-sd docs
```

## Development Notes

Development dependencies are managed with `uv`. See `pyproject.toml` for the
current lint and test configuration.

## License

MIT License. See [LICENSE](LICENSE) for details.

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for version history.
