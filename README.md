# EVE Static Data

`eve-sd` is a CLI and Python API for the
[EVE Online Static Data Export (SDE) HTTP service](https://developers.eveonline.com/docs/services/static-data/).
Use it to:

- Discover releases and download complete JSONL datasets and schemas.
- Keep release snapshots in SQLite for indexed queries or a file store for
  streaming reads, with online and offline sync.
- Generate Python models and converters from stored schemas. Generated
  `msgspec` models validate data during conversion.
- Exercise generated models against stored records and inspect the results.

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

### Choose a storage backend

Both backends store tenant-bound release snapshots, support incremental sync,
retain historical releases, and can generate and exercise models from stored
schemas. They are separate stores and can be used independently.

|             | SQLite database                                                                 | File store                                              |
| ----------- | ------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Best for    | Looking up records by key, paging, counting, or filtering by publication status | Sequentially reading whole datasets with bounded memory |
| Stored data | Records and indexes in an application-managed or user-supplied SQLite file      | Original JSONL files and schemas in a directory         |
| Read API    | Single records or lists of `(key, record)` pairs                                | Iterator of record dictionaries or converted objects    |
| CLI         | `eve-sd db`                                                                     | `eve-sd store`                                          |
| History     | Rollback and range retention                                                    | Rollback; all releases retained                         |
| Integrity   | New records checked for valid index keys                                        | Asset hashes recorded on ingest, checked on demand      |

Neither backend performs full JSON Schema validation on sync. File-store
sync does not parse every record; malformed JSONL is reported when read.
Model exercising performs additional conversion and value checks but is not
full schema validation, except for the msgspec generated models.

Discover the available tenants and releases:

```bash
eve-sd remote tenants
eve-sd remote releases --tenant tranquility
eve-sd remote release --release latest
```

`tranquility` is the default tenant and `latest` is the default remote release.
Choose one of the following workflows; both bind their storage to a tenant.

### SQLite: indexed queries

Database commands support two path modes:

- **Application-managed database:** omit `--db` and eve-sd uses
  `<application-directory>/sde_db.sqlite`.
- **User-supplied database:** pass `--db PATH` to use that SQLite file instead.
  The path can be absolute or relative to the current directory.

Create an empty managed database, sync its first release, and query it:

```bash
eve-sd db init --tenant tranquility
eve-sd db sync
eve-sd db datasets
eve-sd db get --dataset types --key 34
```

The platform default application directory can be changed for an invocation by
putting the global option before the command:

```bash
eve-sd --application-directory ./eve-sd-app db init --tenant tranquility
eve-sd --application-directory ./eve-sd-app db sync
eve-sd --application-directory ./eve-sd-app db datasets
```

All subsequent commands that omit `--db` use
`./eve-sd-app/sde_db.sqlite` when invoked with that same application-directory
selection. The directory can also be selected with
`PFMSOFT_EVE_SD_APPLICATION_DIRECTORY`; see [Output and settings](#output-and-settings).

Each database is bound to the tenant chosen at initialization. Alternatively,
create and seed a database in one operation:

```bash
eve-sd db create --tenant tranquility --download
```

Pass `--db PATH` to any `db` command to create or work with a user-supplied
file:

```bash
eve-sd db init --db ./data/team-sde.db --tenant tranquility
eve-sd db sync --db ./data/team-sde.db
eve-sd db datasets --db ./data/team-sde.db
eve-sd db create --db ./data/seeded-sde.db --tenant tranquility --download
```

An explicit `--db` path takes precedence over the managed location; eve-sd does
not copy, move, or register that file in the application directory. A selected
file remains tenant-bound to the value stored when it was initialized. On
existing databases, `--tenant` is not an open-time override.

Commands never implicitly create a missing database except for `init` and
`create`. Both create missing parent directories as needed. Every other command
requires an existing eve-sd database at the selected path and does not
initialize an arbitrary SQLite file.

Both `init` and `create` refuse to replace an existing path. `init` leaves an
empty target; `create` stages the seeded target and publishes it only on success.
Seeded database `create` requires hard-link support in the destination filesystem.

`db sync` fetches the latest manifest and all schemas, but downloads JSONL only
for dataset versions not already stored. It validates and publishes the release
atomically, leaving the previous current release intact if the operation fails.
It reports dataset additions, changes, reuse, and removals, not record-level
differences. Use `db freshness` to compare local current data versions and
membership with remote latest without changing the managed database. Freshness
does not compare schemas. See [Query SQLite data](#query-sqlite-data) and
[Manage release history](#manage-release-history) for more operations.

### File store: sequential reads

Create a store and seed it with the latest release, then sync or verify it:

```bash
eve-sd store create --store ./data/sde-store --tenant tranquility --download
eve-sd store sync --store ./data/sde-store
eve-sd store verify --store ./data/sde-store
eve-sd store verify --store ./data/sde-store --release RELEASE_ID --dataset types
```

`store create` requires exactly one of `--download` or `--from PATH` and
refuses an existing destination. It stages the initial release before
publishing the store, so a failed create does not leave a usable empty store.
Subsequent syncs download changed dataset versions and reuse unchanged files.
The store keeps published releases and uses a current-release pointer; it has
no automatic retention or garbage collection. Treat the store as
single-writer: concurrent mutations are not supported.
Publishing a new file-store release or complete download requires an atomic
no-replace directory rename (supported on Linux, macOS, and Windows when the
filesystem provides it); unsupported platforms or filesystems report an error.

Use `store releases`, `release`, `datasets`, `schema`, `freshness`, and
`rollback` to inspect and manage releases. The
[file-store Python API](#file-store-python-api) also provides asset paths and
record iterators. The file store does not offer indexed queries, record counts,
publication filtering, paging, or range retention.

### Download and sync separately

To keep a complete download for offline sync into either backend, use fresh
destination paths:

```bash
eve-sd download --to ./downloads --release latest --tenant tranquility
# Substitute the release ID returned by download.
eve-sd db create --db ./data/sde.db --tenant tranquility \
  --from ./downloads/RELEASE_ID
eve-sd store create --store ./data/sde-store --tenant tranquility \
  --from ./downloads/RELEASE_ID
# Update existing targets from another complete release:
eve-sd db sync --db ./data/sde.db --from ./downloads/RELEASE_ID
eve-sd store sync --store ./data/sde-store --from ./downloads/RELEASE_ID
# Compare the downloaded manifest without modifying either target:
eve-sd db freshness --db ./data/sde.db --from ./downloads/RELEASE_ID
eve-sd store freshness --store ./data/sde-store --from ./downloads/RELEASE_ID
```

The download contains every dataset and schema:

```text
downloads/RELEASE_ID/
  RELEASE_ID-manifest.json
  data/DATASET.jsonl
  schemas/DATASET.schema.json
```

Offline sync requires every declared data and schema file, even for unchanged
versions. Freshness reads only the manifest and compares dataset membership
and versions, not schemas or records. Both offline operations make no network
requests. A downloaded directory does not identify its tenant, so ensure it
matches the target tenant; the CLI warns on stderr.

Freshness reports use `target_release_id`, `target_build_number`, and
per-dataset `target_version` for either a local or remote target.

Sync reuses unchanged dataset versions without checking their incoming record
contents. It rejects older releases; use `rollback` for an earlier retained
release. After rollback, sync can reactivate a newer retained release when its
manifest and schemas match.

### Query SQLite data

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

### Generate application models

Generate Python models and dataset-specific converters from the schemas stored
for a release. Choose a format based on how your application uses records:

| Format      | Generated models                | Conversion                                                                                                  |
| ----------- | ------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `typeddict` | Typed dictionaries              | A static typing cast; does not validate or copy records                                                     |
| `dataclass` | Frozen dataclasses              | Constructs objects and checks structure and integer enum members; does not generally validate scalar values |
| `msgspec`   | Frozen `msgspec.Struct` objects | Validates values against the generated types during conversion                                              |

For example, generate all three formats from a database:

```bash
eve-sd db models --db ./data/sde.db --to ./generated \
  --format typeddict --format dataclass --format msgspec
```

For a file store, use the same options with `store models`:

```bash
eve-sd store models --store ./data/sde-store --to ./generated \
  --format typeddict --format dataclass --format msgspec
```

Select one or more formats; repeat `--dataset` to select datasets or omit it
for all datasets. Use `--release RELEASE_ID` for a retained historical release.
The JSON result lists generated files. Existing generated files are protected
unless `--overwrite` is supplied; unrelated files are not replaced.

Each format produces an `eve_sde_FORMAT` package with `models.py` and
`converters.py`. Put the output directory on your application's import path
(for example, run `PYTHONPATH=./generated python your_app.py`), then pass a
dataset-named converter to a query:

```python
from pathlib import Path

import msgspec

from eve_sde_msgspec import converters
from pfmsoft.eve_sd import SdeDatabase

with SdeDatabase.open(Path("./data/sde.db")) as db:
    try:
        record = db.get_record("types", 34, converter=converters.types)
    except msgspec.ValidationError as error:
        print(f"Record does not match the generated model: {error}")
        raise
    if record is not None:
        print(record)
```

The converter also works directly on a record dictionary, or with
`store.iter_records("types", converter=converters.types)` for streaming reads.
`msgspec` checks the generated model's types, required fields, and supported
enum values; it is not a full JSON Schema validator. Sync itself does not
perform this conversion or full schema validation. Generated msgspec packages
require `msgspec`; TypedDict and dataclass packages use only the standard
library.

The equivalent Python API is
`db.generate_models(output=Path("./generated"), formats=("msgspec",))`, or the
same call on `store`. Both accept `datasets`, `release`, `overwrite`, and
`exercise`. Generation uses stored schemas, not the contents of records unless
exercising is requested. Coordinate it with retention as with other queries.
The model and converter module docstrings identify the release, build, and format.
Both modules also expose `RELEASE_ID: str`, `BUILD_NUMBER: int`, and
`RELEASE_DATE: str` constants for programmatic checks and display. `RELEASE_DATE`
is the selected release's ISO-8601 UTC timestamp ending in `Z`, preserving any
fractional seconds; it is not the model generation time.

Generation options and result types are grouped in
[`pfmsoft.eve_sd.model_generation`](src/pfmsoft/eve_sd/model_generation/__init__.py)
and are also available from `pfmsoft.eve_sd`.

Invalid Python names, naming collisions, unsupported schema constructs, and
formatter failures stop generation before files are written. A filesystem
failure during writing can leave some target files changed; the error identifies
the affected paths.

Dataclass and msgspec converters reject unknown model properties, even if a
schema allows them. Regenerate models after schema changes or provide a
different converter. TypedDict converters preserve unknown or missing fields
and enum values; their model docstrings list enum values and any labels.
All formats distinguish omitted fields from explicit null; dataclasses use a
Python 3.15 `sentinel("MISSING")` that serializers must handle, including in
nested objects. Number fields use `int | float`; integer formats `int32` and
`int64` do not enforce ranges.

### Exercise generated models

Optionally retrieve and check every record after generating models:

```bash
eve-sd db models --db ./data/sde.db --to ./generated \
  --format typeddict --format dataclass --format msgspec \
  --exercise --exercise-repeat 3
```

For a file store:

```bash
eve-sd store models --store ./data/sde-store --to ./generated \
  --format typeddict --format dataclass --format msgspec \
  --exercise --exercise-repeat 3
```

`--exercise-repeat` requires `--exercise` and defaults to one trial when omitted.
Omitting `--dataset` selects all datasets in the selected release; otherwise
only selected datasets and formats are exercised. The Python API also supports
file-store sources through `store.generate_models`.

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

The optional typed `result.exercise_report` contains
each dataset/format/trial, failures, schema hashes, release identity, runtime
versions, and timing summaries. Its tagged `source` describes the backend,
path, and storage format version; SQLite reports also include the SQLite runtime
version, while file-store reports include recorded dataset hashes. It is also
saved as `model-exercise.json` in the output root, outside the generated
packages. Existing reports follow `--overwrite` protection, including preflight
refusal before changing generated files. Report writing is atomic.
Without exercising, no worker is started, no records are read, and both exercise
result fields are `None`.

For each dataset and trial, exercising:

1. Times a complete raw read and decodes every JSON record. This baseline is
   shared across formats; do not sum it once per format.
2. Times a separate complete read for each selected format, including JSON
   decoding and its generated converter.
3. Checks counts and each converted root type and recursively normalized value,
   retaining scalar types and missing-versus-null distinctions. SQLite also
   compares the returned record keys against its raw read. These checks happen
   outside the timed reads.

SQLite uses `get_records()` and retains a full raw and converted list for
comparison. The file store consumes JSONL iterators without materializing a
dataset, then rereads and reconverts it in a separate untimed verification pass.
Thus each file-store trial reads the dataset once for the baseline and twice per
format. Both approaches compare every record; neither performs full JSON Schema
validation. TypedDict conversion is an identity cast, not validation. File-store
digest verification is separate and on demand.

Both backends exclude correctness checks from reported read timings, but
they measure different retrieval APIs: SQLite allocates full result lists,
whereas file-store iteration incrementally disposes of objects as it reads.
Use matching dataset versions, schemas, formats, and repeat counts for an
approximate comparison, and account for these differences.

Generation, worker startup, generated imports, and report writing are excluded
from retrieval timings. SQLite result disposal is excluded; streaming
necessarily includes incremental disposal. Summaries are medians of
full-selection totals per trial, not sums across repeats. Reads run in the
reported format order without warmup or cache flushing; GC is collected before
timed reads and remains enabled during them. These are exploratory end-to-end
timings, not controlled cold-cache benchmarks.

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
the selected database or file store with the resolved release ID; end any active
database transaction before requesting exercising. Coordinate retention with
the entire operation. File-store exercising holds only the current record and
converted object during comparison; SQLite reads retain its existing
full-dataset allocation behavior.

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
stderr, so stdout can be redirected directly to a JSON file:

```bash
eve-sd db sync --db ./data/sde.db > sync-report.json
eve-sd download --to ./downloads --quiet
```

Use `--quiet` or `-q` on `download` to suppress its progress. Commands producing JSON
accept `--indent`: the default is 2 spaces, `--indent 0` produces a single
line with separator spaces, and a negative value such as `--indent -1`
produces compact JSON. Run `eve-sd COMMAND --help` for command options.

The standalone CLI creates an application directory, a `logs` subdirectory,
and a commented `config.toml` file. Use
`eve-sd --application-directory PATH COMMAND` to select the directory for one
invocation, or set `PFMSOFT_EVE_SD_APPLICATION_DIRECTORY` in the environment
or a `.env` or `.env.dev` file in the current directory. The explicit option
has highest precedence, followed by the process environment, `.env.dev`,
`.env`, and the platform default.

The default database for standalone `db` commands is
`<application-directory>/sde_db.sqlite`. Omitting `--db` selects this managed
file; passing `--db PATH` selects the supplied file instead without changing
the application directory. The standalone entry point still initializes the
application directory, configuration, and logging when `--db` is provided.
Embedded hosts need `EveSDSettings` only when a command omits `--db`, or when
`init` or `create` must resolve an omitted `--tenant` from configured defaults.

The TOML file configures the tenant used when a command omits `--tenant` and
the standalone root logging level:

```toml
default_tenant = "tranquility"
log_level = "INFO"
```

`log_level` accepts `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. File and
console handlers retain their own thresholds, so this setting filters at the
root logger before those thresholds are applied. Tenant and log-level values
come only from `config.toml`; explicit `--tenant` options override the
configured tenant. Existing databases and file stores remain bound to their
stored tenant.

`eve-sd --version` prints the version without resolving or initializing
application settings. The SDE service URL remains the fixed default
`https://sde.evetech.net/`; it is not configurable. Requests identify the
application with its configured User-Agent.

## Python API

Import `SdeClient`, `SdeDatabase`, and `SdeFileStore` from `pfmsoft.eve_sd`.
The client owns its HTTP connection unless one is injected. `SdeDatabase`
owns an open SQLite connection; both support context managers. `SdeFileStore`
holds no open connection and is not a context manager; each record iterator
owns its file handle.

`get_settings()` validates settings without creating files. Standalone callers
that need the application directories and default `config.toml` should call
`initialize_settings(get_settings(...))`. The standalone CLI performs both
steps automatically before configuring logging.

### SQLite Python API

The Python API accepts the database file path directly and does not
automatically select or create an application directory:

```python
from pathlib import Path

from pfmsoft.eve_sd import SdeClient, SdeDatabase

with SdeClient() as client:
    print(client.list_releases())
    with SdeDatabase.init(Path("./data/sde.db"), tenant=client.tenant) as db:
        report = db.sync(client)
        print(report.release_id, report.added, report.changed)
        print(db.freshness(client))
        print(db.list_datasets())
        print(db.get_record("types", 34))  # None if the key is absent
        print(db.get_paged_records("types", limit=10))
```

Use `SdeDatabase.init(path, tenant=...)` for an empty database,
`SdeDatabase.create(path, tenant=..., source=...)` for a seeded database, and
`SdeDatabase.open(path)` for an existing one. Pass `tenant=...` to `open` when
the caller must enforce an expected tenant; otherwise the database's stored
tenant is used. `init` and `create` create missing parent directories but
refuse to replace an existing path, while `open` requires an existing eve-sd
database.

Applications that want the same managed default as the standalone CLI can use
the resolved setting explicitly:

```python
from pfmsoft.eve_sd.settings import get_settings, initialize_settings
from pfmsoft.eve_sd import init_sde_database

settings = initialize_settings(get_settings())
with init_sde_database(settings) as db:
    print(db.path)
```

The settings-driven factories map a resolved snapshot to the existing
constructors:

```python
from pfmsoft.eve_sd import (
    create_sde_client,
    init_sde_database,
    open_sde_database,
)
from pfmsoft.eve_sd.settings import get_settings, initialize_settings

settings = initialize_settings(get_settings())

with create_sde_client(settings) as client:
    print(client.tenant)

with open_sde_database(settings) as db:
    print(db.path)

with init_sde_database(settings) as db:
    print(db.path)
```

`create_sde_client()` does not make a network request or download data.
`open_sde_database()` requires an existing database and validates the configured
tenant; it never creates a missing file. `init_sde_database()` creates an empty
database and refuses to overwrite an existing path. The factories do not call
`initialize_settings()` or configure logging. Seeded database creation remains
available only through `SdeDatabase.create(...)`.

`get_settings()` and `initialize_settings()` are optional for callers supplying
their own database paths. They should not be replaced by assumptions about the
platform's application-directory location.

To download and sync separately, call `client.download_release(Path("./downloads"))`
and pass the returned path to `db.sync(...)`. Both download and sync
accept an optional `progress` callback receiving `DownloadProgress` events.
The caller must ensure a downloaded release belongs to the database's tenant;
offline sync cannot verify this. If concurrent retention removes data selected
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

### SQLite storage and validation

Release snapshots reference dataset content by dataset and upstream data
version. The upstream version is authoritative: already-stored content is
reused without comparing or integrity-checking its records. Schemas are stored
separately because a data version does not identify a schema. Sync validates
the manifest, required files, schema fields used for indexing, and newly
ingested record keys before publishing; reused records are not revalidated.
It does not perform full JSON Schema validation.
All records are retained, including unpublished records. Publication filtering
is available through the Python record-listing methods.

### File-store Python API

Create an empty store and sync it, or use `SdeFileStore.open(path)` for an
existing store:

```python
from pathlib import Path

from pfmsoft.eve_sd import SdeClient, SdeFileStore

store = SdeFileStore.init(Path("./data/sde-store"), tenant="tranquility")
with SdeClient(tenant=store.tenant) as client:
    report = store.sync(client)
    print(report.release_id, report.added, report.changed)

print(store.get_release().release_id)
print(store.list_releases())
print(store.list_datasets())
print(store.get_schema("types"))
print(store.dataset_path("types"))  # Path to the stored JSONL asset

for record in store.iter_records("types"):
    print(record)
```

Pass a downloaded directory to `store.sync(Path("./downloads/RELEASE_ID"))`
for offline updates. Both backends also provide seeded `create(path, *,
tenant=..., source=...)`, accepting a local path or caller-owned `SdeClient`,
and `freshness(source)` for metadata-only comparisons. The caller must ensure
the download belongs to the target tenant. Online `sync()` accepts an optional
`progress` callback receiving `DownloadProgress` events.

`iter_records()` decodes one JSON object at a time in file order. It returns
dictionaries by default; pass a converter to yield converted objects instead.
For example, after generating the msgspec models and putting the output on the
import path:

```python
from eve_sde_msgspec import converters

for model in store.iter_records("types", converter=converters.types):
    print(model)
```

Read errors and malformed records are reported during iteration; they are not
silently skipped. Exhaust or explicitly close a partially consumed iterator to
release its file handle. `get_release()`, `list_datasets()`, `get_schema()`,
`dataset_path()`, and `iter_records()` can select a retained release using
`release=RELEASE_ID`. `store.rollback(release=OLDER_RELEASE_ID)` changes the
current pointer without removing releases. The file store does not provide a
retention command or API.

File-store snapshots consist of the original release manifest, JSONL datasets,
schemas, and local metadata under the store directory. Reused assets may live
in an earlier release directory; do not edit or remove those files while using
the store. Newly imported or downloaded assets are hashed once. Sync checks
the stored digest before reusing a data or schema asset. Ordinary iteration
does not re-hash assets. To check for later corruption, run `store.verify()`
or use the CLI `store verify`; add `release=` and/or `dataset=` to narrow the
check. Verification reads the selected data and schema assets in full and
checks their recorded sizes and SHA-256 digests.
These locally recorded digests detect accidental changes, not authenticity.
If verification fails, restore from a known-good source or create a fresh
store; verification does not repair files.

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
