# EVE Static Data

`eve-sd` is a CLI and Python API for the
[EVE Online Static Data Export (SDE) HTTP service](https://developers.eveonline.com/docs/services/static-data/).
It discovers releases, downloads JSONL datasets and their schemas, and stores
queryable release snapshots in SQLite.

## Installation

Python 3.15 or newer is required. Install from the repository with
[uv](https://docs.astral.sh/uv/):

```bash
uv tool install --from git+https://github.com/DonalChilde/pfmsoft-eve-sd.git pfmsoft-eve-sd
eve-sd --help
```

Or install the published package with pip:

```bash
python -m pip install pfmsoft-eve-sd
eve-sd --help
```

Or run it from a source checkout:

```bash
git clone https://github.com/DonalChilde/pfmsoft-eve-sd.git
cd pfmsoft-eve-sd
uv sync
uv run eve-sd --help
```

## Get started

Discover the available tenants and releases, then create and sync a database:

```bash
eve-sd remote tenants
eve-sd remote releases --tenant tranquility
eve-sd remote release --release latest
eve-sd db init --db ./data/sde.db --tenant tranquility
eve-sd db sync --db ./data/sde.db
eve-sd db datasets --db ./data/sde.db
eve-sd db get --db ./data/sde.db --dataset types --key 34
```

`tranquility` is the default tenant and `latest` is the default remote release.
Each database is bound to the tenant chosen at initialization. `db init` creates
missing parent directories but refuses to replace an existing path; all other
database commands require an existing database.

`db sync` fetches the latest manifest and all schemas, but downloads JSONL only
for dataset versions not already stored. It validates and publishes the release
atomically, leaving the previous current release intact if the operation fails.
It reports dataset additions, changes, reuse, and removals, not record-level
differences. Use `db freshness --db ./data/sde.db` to compare local current
data versions and membership with remote latest without changing the database.
Freshness does not compare schemas.

### Download and import separately

For an offline import, download a complete release first:

```bash
eve-sd download --to ./downloads --release latest
# Substitute the release ID returned in the JSON result.
eve-sd db import --db ./data/sde.db --from ./downloads/RELEASE_ID
```

The download contains every dataset and schema, organized as:

```text
downloads/RELEASE_ID/
  RELEASE_ID-manifest.json
  data/DATASET.jsonl
  schemas/DATASET.schema.json
```

The output root and missing parent directories are created as needed. A
release is staged before publication, and an existing release directory is
never overwritten. Import reads the complete directory without contacting the
service and atomically publishes the validated release. A download does not
identify its tenant, so import cannot verify it: ensure the download uses the
same tenant as the database. The CLI warns on stderr before importing.

### Query data

```bash
eve-sd db releases --db ./data/sde.db
eve-sd db release --db ./data/sde.db
eve-sd db datasets --db ./data/sde.db
eve-sd db schema --db ./data/sde.db --dataset types
eve-sd db count --db ./data/sde.db --dataset types
eve-sd db get --db ./data/sde.db --dataset types --key 34
eve-sd db records --db ./data/sde.db --dataset types --limit 10 --offset 0
```

Queries default to the current release. For a retained historical snapshot,
add `--release RELEASE_ID` to `release`, `datasets`, `schema`, `count`, `get`,
or `records`. `db get` converts the key to the dataset's declared integer or
string type and exits with an error if the record is missing. `db records`
returns ordered `[key, record]` pairs; its default page size is 100.

The SQLite implementation lives in
[`pfmsoft.eve_sd.database`](src/pfmsoft/eve_sd/database/__init__.py).
Both `from pfmsoft.eve_sd import SdeDatabase` and
`from pfmsoft.eve_sd.database import SdeDatabase` remain supported. The database
package also exports `DATABASE_VERSION` and `load_database_schema`; database
format and behavior are unchanged. Result types and exceptions remain in the
root `models` and `errors` modules.

Direct imports of the former root helper modules `queries`, `importer`, `sync`,
`freshness`, `rollback`, `history`, and `release_dates` must now use
`pfmsoft.eve_sd.database.<module>`. No compatibility aliases are provided.

### Generate application models

Generate model packages from the schemas stored for a release:

```bash
eve-sd db models --db ./data/sde.db --to ./generated \
  --format typeddict --format dataclass --format msgspec
```

Select one or more formats; repeat `--dataset` to select datasets or omit it
for all datasets. Use `--release RELEASE_ID` for a retained historical release.
The JSON result lists generated files. Existing generated files are protected
unless `--overwrite` is supplied; unrelated files are not replaced.

Each selected format produces an `eve_sde_FORMAT` package with `models.py`
and `converters.py`. Shared models appear before dataset-specific models, with
each section sorted alphabetically by name. Put the output directory on your
application's import path, then use a dataset-named converter with a query:

```python
from pathlib import Path

from eve_sde_msgspec import converters
from pfmsoft.eve_sd import SdeDatabase

with SdeDatabase.open(Path("./data/sde.db")) as db:
    record = db.get_record("types", 34, converter=converters.types)
```

The equivalent Python API is
`db.generate_models(output=Path("./generated"), formats=("msgspec",))`;
it also accepts `datasets`, `release`, `overwrite`, and `exercise`. By default,
generation uses stored schemas, not the contents of records. Coordinate it with
retention as with other queries. The model and converter module docstrings
identify the release, build, and format.
Both modules also expose `RELEASE_ID: str`, `BUILD_NUMBER: int`, and
`RELEASE_DATE: str` constants for programmatic checks and display. `RELEASE_DATE`
is the selected release's ISO-8601 UTC timestamp ending in `Z`, preserving any
fractional seconds; it is not the model generation time. The constants match
across formats and between models and converters generated for the same release.

Generation options and result types are grouped in
[`pfmsoft.eve_sd.model_generation`](src/pfmsoft/eve_sd/model_generation/__init__.py):

```python
from pfmsoft.eve_sd.model_generation import ModelExerciseOptions, ModelGenerationResult
```

Existing imports from `pfmsoft.eve_sd` remain supported and refer to the same
types. Direct imports of generation types from `pfmsoft.eve_sd.models` must
instead use the subpackage. The former implementation modules `model_schema`,
`model_render`, `model_exercise`, and `_model_exercise_worker` have moved to
`model_generation.schema`, `.render`, `.exercise`, and `._worker`, respectively;
there are no compatibility aliases. Pickles referring to the old class module
paths also require migration. Generated package names and source are unchanged.

Invalid Python names, naming collisions, unsupported schema constructs, and
formatter failures stop generation before files are written. A filesystem
failure during writing can leave some target files changed; the error identifies
the affected paths.

Dataclass and msgspec converters reject unknown model properties, even if a
schema allows them. Regenerate models after schema changes or provide a
different converter. `msgspec` validates values during conversion. TypedDict
converters only cast the original dictionary for static typing: they neither
copy nor validate it, and preserve unknown or missing fields and enum values.
TypedDict model docstrings list enum values and any labels. Dataclass converters
construct named integer enum members but do not generally validate other scalar
values. All formats distinguish omitted fields from explicit null;
dataclasses use a Python 3.15 `sentinel("MISSING")` that serializers must
handle, including in nested objects. Number fields use `int | float`; integer
formats `int32` and `int64` do not enforce ranges. Generated TypedDict and
dataclass packages use only the standard library, while msgspec packages
require msgspec.

### Exercise generated models

Optionally retrieve and check every record after generating models:

```bash
eve-sd db models --db ./data/sde.db --to ./generated \
  --format typeddict --format dataclass --format msgspec \
  --exercise --exercise-repeat 3
```

`--exercise-repeat` requires `--exercise` and defaults to one trial when omitted.
Omitting `--dataset` selects all datasets in the selected database release;
otherwise only selected datasets and formats are exercised. File-backed sources
are not supported.

The equivalent Python API is:

```python
from pathlib import Path

from pfmsoft.eve_sd import ModelExerciseError, ModelExerciseOptions, SdeDatabase

with SdeDatabase.open(Path("./data/sde.db")) as db:
    try:
        result = db.generate_models(
            output=Path("./generated"),
            formats=("dataclass", "msgspec", "typeddict"),
            exercise=ModelExerciseOptions(repeats=3),
        )
    except ModelExerciseError as error:
        # Generated packages and the completed diagnostic report are preserved.
        print(error.result.exercise_report_path)
        raise
    print(result.exercise_report_path)
```

The optional typed `result.exercise_report` contains each dataset/format/trial,
failures, schema hashes, release identity, runtime versions, and timing summaries.
It is also saved as `model-exercise.json` in the output root, outside the
generated packages. Existing reports follow `--overwrite` protection, including
preflight refusal before changing generated files. Report writing is atomic.
Without exercising, no worker is started, no records are read, and both exercise
result fields are `None`; existing CLI output is unchanged.

Each trial times one complete `get_records()` call without conversion, then a
complete read for each format using its generated converter. The raw baseline
is shared across formats, not an additional baseline per format. Timings include
SQLite retrieval, JSON decoding, and optional conversion. Verification checks
every record's count, key, root model representation, and recursively normalized
value, retaining scalar types and missing-versus-null distinctions.

Generation, worker startup, generated imports, correctness checks, result
disposal, and report writing are excluded from retrieval timings. Summaries are
medians of full-selection totals per trial, not sums across repeats. Reads run
in the reported format order without warmup or cache flushing; GC is collected
before reads and remains enabled during them. These are exploratory end-to-end
timings, not cold-cache benchmarks or full JSON Schema validation.

Expected conversion/verification failures are collected across datasets and
formats. A failed baseline blocks its comparisons while other datasets continue.
Failed or blocked comparisons do not receive successful full-dataset statistics,
and summaries exclude incomplete trials. Any collected failure raises
`ModelExerciseError`, with `.report` and `.result` available to API callers.
The CLI exits nonzero, leaves stdout empty, and reports the diagnostic path on
stderr. Unexpected worker failures propagate explicitly and may prevent a
completed report from being written.

The worker loads freshly generated packages without changing the caller's
import state and checks their release metadata before using them. It reopens
the same database with the resolved release ID; end any active database
transaction before requesting exercising. Coordinate retention with the entire
operation. Memory must accommodate one raw dataset plus one converted dataset
and the retrieval API's intermediate allocations.

### Manage release history

Releases remain available locally until removed. Use IDs from `db releases`
in the following commands:

```bash
eve-sd db rollback --db ./data/sde.db --release OLDER_RELEASE_ID
eve-sd db retain --db ./data/sde.db --current CURRENT_ID --oldest OLDEST_ID
# After reviewing the preview, add --apply to make the changes.
eve-sd db retain --db ./data/sde.db --current CURRENT_ID --oldest OLDEST_ID --apply
```

Rollback verifies an earlier retained release and makes it current without
deleting history. Retention keeps the inclusive range from `--oldest` through
`--current`, makes `--current` active, and removes releases outside the range.
Releases are ordered by UTC release date and then release ID. Retention is a
preview unless `--apply` is provided; it removes dataset content and schemas
only when no retained release references them. Removed snapshots may no longer
be available from the upstream service.

Do not run database queries while a retention action is in progress. Ensure
queries from all processes have finished before starting retention, and wait
for it to finish before starting new queries. This coordination is the caller's
responsibility; eve-sd does not enforce it.

### Output and settings

Commands write JSON results to stdout; errors and download progress go to
stderr. `db sync` does not report download progress, so its stdout can be
redirected directly to a JSON file:

```bash
eve-sd db sync --db ./data/sde.db > sync-report.json
eve-sd download --to ./downloads --quiet
```

Use `--quiet` or `-q` to suppress download progress. Commands producing JSON
accept `--indent`: the default is 2 spaces, `--indent 0` produces a single
line with separator spaces, and a negative value such as `--indent -1`
produces compact JSON. Run `eve-sd COMMAND --help` for command options.

The standalone CLI creates an application directory and a `logs` subdirectory.
Set `PFMSOFT_EVE_SD_APPLICATION_DIRECTORY` in the environment or a `.env` or
`.env.dev` file in the current directory to change its location. The SDE
service URL defaults to `https://sde.evetech.net/` and is not configured by
these settings. Requests identify the application with its configured
User-Agent.

## Python API

Use `SdeClient` for remote operations and `SdeDatabase` for local storage.
Both support context managers. The following creates a new database; use
`SdeDatabase.open(path)` for an existing one:

```python
from pathlib import Path

from pfmsoft.eve_sd import SdeClient, SdeDatabase

with SdeClient() as client:
    print(client.list_releases())
    with SdeDatabase.create(Path("./data/sde.db"), tenant=client.tenant) as db:
        report = db.sync(client)
        print(report.release_id, report.added, report.changed)
        print(db.freshness(client))
        print(db.list_datasets())
        print(db.get_record("types", 34))  # None if the key is absent
        print(db.get_paged_records("types", limit=10))
```

To download and import separately, call `client.download_release(Path("./downloads"))`
and pass the returned path to `db.import_release(...)`. Both download and sync
accept an optional `progress` callback receiving `DownloadProgress` events.
The caller must ensure a downloaded release belongs to the database's tenant;
offline import cannot verify this. If concurrent retention removes data selected
for reuse during sync, retry the failed sync to download the missing data.
An injected HTTP client remains caller-owned; eve-sd sets its User-Agent per
request without changing the injected client's default headers.

`get_records` returns the complete dataset in memory; use `get_paged_records`
to limit the number of records returned. Both return ordered `(key, record)`
pairs and accept `published=True` or `published=False` to filter before
pagination. The default, `published=None`, includes all records. Filtering
raises `ValueError` if the selected release's dataset schema does not declare
`published`. Integer record keys and pagination values must fit SQLite's
signed 64-bit integer range. `get_release`, `list_datasets`, `get_schema`,
`count`, `get_record`, `get_records`, and `get_paged_records` accept a
`release=` ID for historical queries. `get_release`
returns a `ReleaseManifest` whose `raw` field preserves the complete upstream
manifest. For history operations, `db.rollback(release=...)` preserves retained
releases, and `db.retain_release_range(current=..., oldest=...)` previews by
default; pass `dry_run=False` to apply.

`get_record`, `get_records`, and `get_paged_records` also accept an optional
`converter` callable. It receives each decoded record dictionary and returns
the application-defined value; list results retain their keys and ordering.
For example, with an application-defined `TypeRecord` msgspec struct:

```python
import msgspec

record = db.get_record(
    "types", 34, converter=lambda value: msgspec.convert(value, TypeRecord)
)
```

Missing records return `None` without calling the converter; empty lists do not
call it either. Converter exceptions propagate. A converter returning `None`
for a found record cannot be distinguished from a missing record by the return
value alone. Without a converter, the methods continue to return dictionaries.

### Storage and validation

Release snapshots reference dataset content by dataset and upstream data
version. The upstream version is authoritative: already-stored content is
reused without comparing or integrity-checking its records. Schemas are stored
separately because a data version does not identify a schema. Import and sync
validate the manifest, required files, schema fields used for indexing, and
record keys before publishing. They do not perform full JSON Schema validation.
All records are retained, including unpublished records. Publication filtering
is available through the Python record-listing methods.

### Embed the CLI

Mount `pfmsoft.eve_sd.cli.app` in another Typer application. The reusable app
does not configure logging or initialize settings; the host owns those and may
provide an `EveSDSettings` instance in its context:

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

## Development

Dependencies are managed with `uv`. For example, run
`uv run pytest tests/pfmsoft/eve_sd/test_client.py` for the HTTP client tests,
`uv run ruff check src/pfmsoft/eve_sd/client.py` for lint, and
`uv run ruff format --check src/pfmsoft/eve_sd/client.py` for formatting.
See [pyproject.toml](pyproject.toml) for the current configuration.

## License and changelog

MIT License; see [LICENSE](LICENSE). See [CHANGELOG.md](CHANGELOG.md) for
version history.
