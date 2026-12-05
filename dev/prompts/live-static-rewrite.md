# Live Static Rewrite

## Goal and scope

Replace the archive-based implementation with a Python 3.15+ CLI and Python API
for the [EVE SDE HTTP service](https://developers.eveonline.com/docs/services/static-data/).
Use JSONL for complete datasets, JSON for metadata and schemas, SQLite for local
storage, and msgspec for record serialization and deserialization. The API is
the primary interface; the CLI calls the same application operations.

This is a **breaking rewrite**: existing databases must be rebuilt, and obsolete
archive-oriented Python APIs and CLI commands need not be preserved. Keep all
records, including unpublished records and records without a `published` field.
Querying or filtering by `published` and generating frozen TypedDicts and
dataclasses are deferred until after the basic database functionality.

Out of scope: ZIP download/unpacking, YAML, FlatBuffers, format conversion,
inferring schemas from data, Markdown schema reports, and model generation.
Inspecting and retrieving the official JSON schemas remains in scope.

## References and observations

- [Official static data documentation](https://developers.eveonline.com/docs/services/static-data/)
  and [announcement](https://developers.eveonline.com/blog/the-sde-over-http-static-data-dynamically).
- [Service root](https://sde.evetech.net/) lists tenants;
  [Tranquility](https://sde.evetech.net/tranquility/) lists releases, and
  [latest](https://sde.evetech.net/tranquility/latest/) provides the manifest.
- Local examples: [tenants](example-data/tenants.json),
  [release list](example-data/latest.json),
  [release metadata](example-data/release-metadata.json), and
  [download script](example-data/sde-download-progress.sh).
- The service retains only the current and previous releases. A release ID,
  not a build number, identifies a snapshot: multiple releases may share a
  build number. Manifest links point to a specific release; resolve `latest`
  once and use those links for the entire operation.
- A table's `version` changes when its **data** changes. Do not assume it also
  identifies its schema. Fetch each release's schemas independently, and
  compare their content separately.
- Every table has a schema with `x-sde-key`. The local 20261202 example has
  104 schemas: 98 integer-keyed and six string-keyed. This is an observation,
  not a guarantee about future releases. The `published` property appears in
  six of those schemas and may be optional in individual records.
- `_changes`, `_schemaChangelog`, and `_sde` are ordinary manifest tables for
  download, storage, and queries; do not silently omit them.

## Download and ingestion

1. Discover tenants and releases or fetch a selected release manifest. Default
   to `tranquility` and `latest`; support an explicit retained release ID.
2. A full download writes the manifest, **every** table's JSONL, and **every**
   record schema, matching the example script's layout:

   ```text
   <output>/<release>/
     <release>-manifest.json
     data/<dataset>.jsonl
     schemas/<dataset>.schema.json
   ```

   Stage in a sibling temporary directory and publish only on success. Refuse
   an existing destination; report failures rather than leaving a successful-
   looking partial release. Follow manifest URLs, handle redirects and HTTP
   decompression, bound concurrency and retries, and report progress without
   mixing it with machine-readable stdout.
3. Allow both importing a complete downloaded directory and syncing directly
   from the service. Import checks the manifest, expected files, release
   identity, JSONL and schemas before publishing a release. Direct sync fetches
   the latest manifest, all schemas, and only data whose dataset/version is not
   already stored. Either route produces the same database representation.
4. Stream JSONL records; validate that the schema declares an `x-sde-key` and
   that each record has a valid, unique integer or string key of the declared
   type. Reject booleans as integer keys and reject keys outside SQLite's
   signed 64-bit integer range. Treat unsupported key types, malformed JSON,
   missing files, duplicate keys, and invalid publication values as errors.
   Store each complete record as msgspec-encoded JSON bytes.
5. Publication is a nullable indexed column populated at import: `true` and
   `false` represent explicit boolean values, and `NULL` means the field is
   absent. This preserves the information for future filtering; the initial
   API and CLI queries return all records without a publication filter.
6. Publish an imported or synchronized release atomically, only after all of
   its tables and schemas are available and validated. On network, parse,
   integrity, or database failure, the previous current release remains
   queryable. Bound memory and avoid exposing incomplete staging data.
   Concurrent writers must not publish conflicting snapshots.

## Database and release history

Use one tenant per database, recorded on creation. Reject a mismatched tenant.
The logical model is:

- **Release**: tenant, release ID, build number, release date, and the complete
  original release metadata/manifest. Release IDs are unique within a tenant.
- **Dataset content**: dataset name, upstream data version, key metadata, and
  its records. Identical `(tenant, dataset, data version)` content is reused
  across releases; do not duplicate records for unchanged data.
- **Schema**: the full JSON schema, identified by content independently of the
  dataset data version. A release/dataset association references both the
  data content and the schema applicable to that release.
- **Release membership**: the exact set of dataset names and versions in the
  manifest. A removed dataset is absent from the newer release; historical
  release queries can still find it. Never merge removed datasets into the
  current view.
- **Records**: index by content identity and typed key, with JSON bytes and the
  nullable `published` index. Keep integer and string keys distinct.

Each release/dataset association makes release ID, date, build number, dataset
name, data version, and schema available for every record without copying the
release metadata into every record. If the schema changes while the data
version does not, store the new schema association. If the key declaration or
type changes, revalidate and reindex the reused content against the new schema
or fail explicitly; never reuse an incompatible index.

The current release is the latest **successfully imported** snapshot, not an
independently selected latest version of each dataset. Default queries use
that complete snapshot. An explicit release selects a retained local snapshot.
Import/sync must not silently replace current with an older release; reject an
older import while allowing an idempotent re-import of the same snapshot.
Preserve full historical snapshots locally until an explicit purge. Purge
keeps the current release and its required data and schemas, removes older
release associations and manifests, and garbage-collects only content and
schemas no longer referenced by the current release. Historical queries after
purge fail clearly. Preview the removal before committing it.

## Proposed public Python API

The following is the intended public contract, not existing code. Export these
names from `pfmsoft.eve_sd`; define explicit typed result objects and exceptions
in the implementation. All path parameters accept `pathlib.Path`. Network
operations accept an optional progress callback; applications can also disable
progress. The HTTP client and filesystem are injectable in tests.

```python
from pathlib import Path
from pfmsoft.eve_sd import SdeClient, SdeDatabase

client = SdeClient(tenant="tranquility")
tenants = client.list_tenants()
releases = client.list_releases()
manifest = client.get_release(release="latest")
directory = client.download_release(Path("./sde"), release="latest")

# create() creates a new database and refuses an existing path; open() requires
# an existing rewrite-format database and checks its schema version.
SdeDatabase.create(Path("./sde.db"), tenant="tranquility")
with SdeDatabase.open(Path("./sde.db")) as db:
    db.import_release(directory)       # complete local download
    result = db.sync(client)           # latest release, incremental
    freshness = db.freshness(client)   # compare without changing the database
    local_releases = db.list_releases()
    current = db.get_release()         # or get_release(release="...")
    datasets = db.list_datasets()      # or list_datasets(release="...")
    schema = db.get_schema("types")    # or get_schema("types", release="...")
    count = db.count("types")
    record = db.get_record("types", 587)
    page = db.get_records("types", limit=50, offset=0)
    old_page = db.get_records("types", release="20261201T110701Z")
    preview = db.purge_history(dry_run=True)
    # db.purge_history(dry_run=False)  # explicitly destructive
```

Contract details:

- `list_tenants()` and `list_releases()` return ordered typed summaries;
  `get_release()` returns complete manifest metadata, not just a build number.
  The database's `list_releases()` returns retained releases, newest first;
  the remote list contains only releases still available upstream.
- Dataset summaries include name, data version, key field/type, record count,
  schema identity and whether the schema declares `published`. Release and
  dataset results expose their provenance. Full manifest and schema results
  are JSON objects.
- `get_record(dataset, key, *, release=None)` returns a decoded JSON object or
  `None` when that key is absent. `get_records(dataset, *, release=None,
  limit=100, offset=0)` returns an iterable of `(key, record)` pairs ordered by
  the dataset's key type; `count()` accepts the same release selector.
  Reject negative offsets and nonpositive limits.
  Invalid datasets, releases, key types, database formats and other invalid
  requests raise explicit exceptions; a missing record is not an invalid key.
  Numeric-looking string keys remain strings.
- `sync()` and `import_release()` return a summary including release ID and
  added, changed, reused, and removed dataset names. Repeating an identical
  release is a no-op; conflicting metadata for an existing release is an
  error. A manifest is the authority for removed datasets.
- `freshness()` compares the local current manifest to a freshly fetched
  remote manifest without importing data. Report local/remote release IDs and
  builds and per-dataset `added`, `removed`, `changed`, or `unchanged` based
  on membership and data version. These statuses describe local-to-remote
  changes; they do not claim schema freshness when schemas have not been
  compared. Report an empty database explicitly, rather than as up to date.
- `purge_history(dry_run=True)` reports release IDs and reclaimable content;
  the default is non-destructive. Explicitly document that upstream retention
  may make purged historical snapshots impossible to recover.

## Proposed CLI

`eve-sd` remains the entry point. The commands below expose the API operations;
names and flags are proposed as part of this plan, not currently implemented.
Use JSON for structured stdout, diagnostics/progress on stderr, a nonzero exit
status for errors, and `--quiet` to suppress progress. Query commands open an
existing database rather than implicitly creating one.

| Command | Purpose |
| --- | --- |
| `eve-sd remote tenants` | List available tenants. |
| `eve-sd remote releases --tenant tranquility` | List available remote releases. |
| `eve-sd remote release --tenant tranquility --release latest` | Show the complete selected manifest. |
| `eve-sd download --to ./sde --tenant tranquility --release latest` | Download a complete release and schemas to the layout above. |
| `eve-sd db init --db ./sde.db --tenant tranquility` | Create an empty database; refuse an existing path. |
| `eve-sd db import --db ./sde.db --from ./sde/<release>` | Import a complete local release. |
| `eve-sd db sync --db ./sde.db` | Incrementally synchronize the latest release for the database tenant. |
| `eve-sd db freshness --db ./sde.db` | Compare the local current release with remote latest; do not modify the DB. |
| `eve-sd db releases --db ./sde.db` | List retained local releases. |
| `eve-sd db release --db ./sde.db [--release <id>]` | Show a full stored manifest; default to current. |
| `eve-sd db datasets --db ./sde.db [--release <id>]` | List datasets and metadata for a snapshot. |
| `eve-sd db schema --db ./sde.db --dataset types [--release <id>]` | Show the stored JSON schema. |
| `eve-sd db count --db ./sde.db --dataset types [--release <id>]` | Count records. |
| `eve-sd db get --db ./sde.db --dataset types --key 587 [--release <id>]` | Fetch one record; parse the key according to the dataset schema. |
| `eve-sd db records --db ./sde.db --dataset types [--limit 100] [--offset 0] [--release <id>]` | Return ordered `(key, record)` pairs as a JSON array. |
| `eve-sd db purge --db ./sde.db [--apply]` | Preview by default; `--apply` removes history as described above. |

`db get` emits the record object; a missing record is an error with a nonzero
exit status. Other query commands emit arrays or objects corresponding to the
API results. `db freshness` reports differences as data, not a command failure;
connection and validation failures are errors. Schema and record output go to
stdout so callers can redirect them to files.

## Implementation sequence and acceptance checks

1. Define the typed API/results, JSON metadata parsing, errors and versioned
   SQLite format. Validate the entire checked-in example manifest and scan its
   schemas for supported keys; retain representative fixtures.
2. Implement bounded, release-pinned downloads and offline import, then direct
   incremental sync. Make snapshot publication atomic and preserve history.
3. Implement release-aware queries, freshness, and
   preview/apply history purge. Add the CLI as a thin adapter around the API.
4. Remove obsolete archive/format/schema-report functionality and update
   README, in-app documentation, dependencies, and migration/rebuild guidance.
   Preserve only functionality consistent with the new scope.
5. Use mocked HTTP and small fixtures to cover: same-build distinct releases;
   unchanged versus changed data; schema-only changes; added and removed
   datasets; string/integer keys; missing/false/true publication values;
   default and historical queries; local import versus sync; failed and
   interrupted updates; malformed or incomplete input; idempotency; tenant
   mismatch; concurrent writers; and preview/apply purge with shared content.
   Exercise CLI/API parity, JSON output, exit statuses, and progress on stderr.
6. Test with Python 3.15 using focused pytest runs, then appropriate project
   lint/format checks. As an optional manual integration check, download a
   real full release, verify manifest/table/schema counts and representative
   key queries, sync again, and confirm unchanged datasets are not downloaded.
   Network-dependent integration checks must not be required for unit tests.
