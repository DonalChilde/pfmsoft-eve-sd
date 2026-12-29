# Python API

Import `SdeClient`, `SdeDatabase`, and `SdeFileStore` from `pfmsoft.eve_sd`.
The client owns its HTTP connection unless one is injected. `SdeDatabase`
owns an open SQLite connection; both support context managers. `SdeFileStore`
holds no open connection and is not a context manager; each record iterator
owns its file handle.

`get_settings()` validates settings without creating files. Standalone callers
that need the application directories and default `config.toml` should call
`initialize_settings(get_settings(...))`. The standalone CLI performs both
steps automatically before configuring logging.

## Remote client

`SdeClient(tenant="tranquility", *, client=None, service_root_url=...,
max_concurrency=8, max_retries=2)` creates a tenant-bound client. Construction
does not make a request. `list_tenants()`, `list_releases()`, and
`get_release(release="latest")` discover service metadata;
`download_release(output_root, *, release="latest", progress=None)` returns
the path of a complete, pinned release directory. `close()` closes an owned
HTTP client, but not a caller-injected client. Download callbacks receive
`DownloadProgress` events; a callback exception fails the download.

## SQLite Python API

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
    open_sde_database,
)
from pfmsoft.eve_sd.settings import get_settings, initialize_settings

settings = initialize_settings(get_settings())

with create_sde_client(settings) as client:
    print(client.tenant)

# Use this only when the managed database already exists:
with open_sde_database(settings) as db:
    print(db.path)
```

For a new managed database, import and use `init_sde_database(settings)`
**instead of** `open_sde_database(settings)`; it refuses an existing path.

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
For online database sync, a malformed or incomplete remote manifest raises
`ManifestError`, not `RemoteError`; an invalid local manifest raises
`ReleaseImportError`.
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

Pass `localized="fr"` or a `LocalizedLanguage` value to `get_record`,
`get_records`, or `get_paged_records` to replace schema-identified Localized
objects with strings. The schema, not the shape of an arbitrary record value,
identifies these fields. The requested translation is preferred, with English
as fallback. If neither exists, a present optional field becomes `None`, and
a required field becomes `"NotAvailable"`. Missing optional fields and their
parent objects remain absent. Localization checks only the localized values it
uses; ordinary reads do not validate whole records. A malformed localized
value raises `ReleaseIntegrityError` when localization is requested.

`get_record`, `get_records`, and `get_paged_records` also accept an optional
`converter` callable. It receives each decoded record dictionary and returns
the application-defined value; when localization is requested, it receives the
localized record. List results retain their keys and ordering.
For example, with an application-defined `TypeRecord` msgspec struct, the
following is an illustrative fragment requiring an open `db`:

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

## SQLite storage and validation

Release snapshots reference dataset content by dataset and upstream data
version. The upstream version is authoritative: already-stored content is
reused without comparing or integrity-checking its records. Schemas are stored
separately because a data version does not identify a schema. Sync validates
the manifest, required files, schema fields used for indexing, and newly
ingested record keys before publishing; reused records are not revalidated.
It does not perform full JSON Schema validation.
All records are retained, including unpublished records. Publication filtering
is available through the Python record-listing methods.

## File-store Python API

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
import path, this fragment uses an existing `store`:

```python
from eve_sde_msgspec import converters

for model in store.iter_records("types", converter=converters.types):
    print(model)
```

Pass `localized="fr"` or a `LocalizedLanguage` value to select localized
fields using the selected release's schema. Translation fallback, optional
field behavior, and the limited localized-value checks match the SQLite API.
The iterator pins its release when iteration first advances. Do not update
the store while an iterator is active. A malformed localized value raises
`FileStoreIntegrityError`.

Read errors and malformed records are reported during iteration; they are not
silently skipped. Converter `TypeError`, `ValueError`, and `OSError` exceptions
are wrapped in `FileStoreIntegrityError` with the original exception as their
cause. A converter `StopIteration` becomes `RuntimeError` with the original
exception as its cause; other converter exceptions propagate unchanged.
Exhaust or explicitly close a partially consumed iterator to release its file
handle.
`get_release()`, `list_datasets()`, `get_schema()`,
`dataset_path()`, and `iter_records()` can select a retained release using
`release=RELEASE_ID`. `store.rollback(release=OLDER_RELEASE_ID)` verifies the
target manifest and reads all its data and schema assets in full to check their
hashes and sizes before changing the current pointer. An integrity failure
leaves the current release unchanged. Rollback does not remove releases; the
file store does not provide a retention command or API.

File-store snapshots consist of the original release manifest, JSONL datasets,
schemas, and local metadata under the store directory. Reused assets may live
in an earlier release directory; do not edit or remove those files while using
the store. Newly imported or downloaded assets are hashed once. Sync checks
the stored digest before reusing a data or schema asset. Ordinary iteration
does not re-hash assets. To check for later corruption, run `store.verify()`
or use the CLI `store verify`; add `release=` to select a release and
`dataset=` to limit which data and schema assets are read in full and checked
against their recorded SHA-256 digests.
Verification still checks metadata, paths, existence, and sizes for every
dataset in the selected release, so damage to another dataset can fail the
check. Opening the store also validates its current release, even when a
different release is selected for verification.
These locally recorded digests detect accidental changes, not authenticity.
If verification fails, restore from a known-good source or create a fresh
store; verification does not repair files.

## Embed the CLI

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

## Public result and error types

The package root also exports these groups:

| Names | Purpose |
| --- | --- |
| `TenantSummary`, `RemoteReleaseSummary`, `ReleaseSummary`, `DatasetSummary` | Discovery and local SQLite metadata; file-store `list_datasets()` returns `FileDatasetSummary` objects without record counts. |
| `DatasetManifest`, `ReleaseManifest`, `RecordSchema`, `KeyType` | Parsed manifest, schema, and indexed key metadata. `raw` preserves complete upstream mappings. |
| `DownloadProgress`, `ImportSummary`, `DatasetFreshness`, `FreshnessReport`, `FreshnessStatus`, `RollbackResult`, `RetainReleaseRangeResult` | Download, sync, comparison, and history results. |
| `LocalizedLanguage` | Supported language selectors for localized record reads. |
| `ModelFormat`, `ModelGenerationResult`, `ModelExerciseOptions`, `ModelExerciseFailure`, `ModelExerciseTrial`, `ModelExerciseSummary`, `ModelExerciseReport` | Model generation and optional exercise settings and results. |
| `SQLiteExerciseSource`, `FileStoreExerciseSource`, `ModelExerciseSource` | Tagged report source metadata. |
| `parse_release_manifest`, `parse_record_schema` | Parse upstream manifest and index-relevant schema metadata. |

Catch `SdeError` for domain errors, or a more specific exported exception:
`ManifestError`, `SchemaError`, `RemoteError`, `DownloadError`,
`ReleaseImportError`, `IncompatibleSchemaError`, `DatabaseError`,
`DatabaseFormatError`, `DatasetNotFoundError`, `InvalidRecordKeyError`,
`ReleaseIntegrityError`, `ReleaseNotFoundError`, `RollbackError`,
`TenantMismatchError`, or `ModelExerciseError`. File-store-specific
`FileStoreError` and its subclasses are available from
`pfmsoft.eve_sd.errors`, not the package root. Standard exceptions such as
`ValueError`, `FileExistsError`, and `OSError` can also be raised.

`generate_models` on both `SdeDatabase` and the file store accepts
`localized=True` to generate [localized models](models.md#generate-localized-models).

`ModelExerciseError` exposes `.result` and `.report`; see
[model exercise](models.md#exercise-generated-models).
