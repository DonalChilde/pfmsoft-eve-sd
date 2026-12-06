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
  six of those schemas. Whether eve-sd indexes publication state is determined
  by the schema's `published` declaration.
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

   Treat the output path as a root directory and write the release to
   `<output>/<release>`. Stage in a sibling temporary directory and publish
   only on success. Refuse an existing release destination; the output root may
   already exist. Report failures rather than leaving a successful-looking
   partial release. Follow manifest URLs, handle redirects and HTTP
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
   signed 64-bit integer range. If the schema declares a `published` property,
   require each record to contain a boolean value and index it as `true` or
   `false`; missing or non-boolean values are errors. If the schema does not
   declare `published`, store `NULL` in the publication index for every record.
   Treat unsupported key types, malformed JSON, missing files, and duplicate
   keys as errors. Store each complete record as msgspec-encoded JSON bytes.
   Preserve schemas for retrieval and display, but do not validate complete
   records against their JSON Schemas or guarantee general schema compliance.
   Assume incoming data matches its schema; validate only the schema and data
   portions eve-sd relies on, such as key extraction and publication state,
   and report meaningful errors when those portions are invalid.
5. Publication is a nullable indexed column populated at import according to
   the schema: `true` and `false` represent boolean values when the schema
   declares `published`, and `NULL` means the schema does not declare it. This
   preserves the information for future filtering; the initial API and CLI
   queries return all records without a publication filter.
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
  across releases; do not duplicate records for unchanged data. If a
  `(dataset, data version)` is encountered with different content, fail
  explicitly as an upstream inconsistency; never replace the stored content.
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
version does not, store the new schema association only if the schema remains
compatible with the indexes for the reused content. Changes to the key
declaration or type, or to whether/how `published` is indexed, are incompatible
and must fail explicitly; never reuse or mutate an incompatible index. A
rejected update leaves the current snapshot unchanged and clearly advises
reinitializing the database from a complete download of the target release.

The current release is the active, successfully imported snapshot, not an
independently selected latest version of each dataset. A successful import or
sync normally advances it; an explicit rollback can select an older retained
snapshot. Default queries use the current complete snapshot. An explicit
release selects a retained local snapshot without changing current.
For that release, the current manifest, schemas, dataset membership, keys,
and decoded records must be logically equivalent to an independent full
download of the same pinned release. Byte-for-byte JSONL identity and a
snapshot export command are not required.
Import/sync must not silently replace current with an older release; reject an
older import while allowing an idempotent re-import of the same snapshot.
Re-importing an already retained release does not change current. Order
releases by normalized UTC release date, breaking ties by release ID.

### Rollback and retention

- Roll back explicitly to an earlier retained release without network access.
  Verify that the target snapshot and its referenced content are intact, then
  atomically switch `current_release_id`. Leave all releases and data in
  place. Selecting current is a no-op; an unknown, purged, newer, incomplete,
  or corrupt target fails without changing current.
- A normal sync after rollback advances current to remote latest again,
  including when that release is already retained. Reuse its intact content
  without redownloading it; do not treat an already retained release as a
  reason to leave the rolled-back release active. A remote latest older than
  current is an error, not an implicit rollback.
- Purge is separate from rollback and requires an explicit scope relative to
  current: `older`, `newer`, or `all` other releases. After rollback, use
  `newer` to remove only later releases and keep current and older history.
  Use `all` when the goal is to keep exactly one complete current snapshot.
  Always preview by default; applying a purge removes selected release
  associations and manifests and garbage-collects content and schemas only
  when no retained release references them. Historical queries for purged
  releases fail clearly.
- Integrity checks can detect accidental local damage, not determine whether
  upstream data was semantically wrong. A rollback cannot fix content shared
  with the target release or recover an older release that was never retained
  or has been purged. If target content is damaged or missing, fail explicitly;
  recovery requires an intact backup or a still-available upstream release.
  Do not silently reselect the broken release or claim a successful repair.

### Proposed SQLite schema

This is the initial design for a new database, not a migration. Enable foreign
keys on every connection and use `PRAGMA user_version` to identify the database
format. A singleton settings row binds the database to one tenant and points
to the active retained release; it is `NULL` in an empty DB.

```sql
PRAGMA foreign_keys = ON;
PRAGMA user_version = 1;

CREATE TABLE releases (
    release_id    TEXT PRIMARY KEY,
    build_number  INTEGER NOT NULL,
    release_date  TEXT NOT NULL,
    manifest_json BLOB NOT NULL,
    manifest_hash TEXT NOT NULL
) STRICT;

CREATE TABLE database_settings (
    singleton          INTEGER PRIMARY KEY CHECK (singleton = 1),
    tenant             TEXT NOT NULL,
    current_release_id TEXT REFERENCES releases(release_id)
) STRICT;

CREATE TABLE dataset_content (
    content_id    INTEGER PRIMARY KEY,
    dataset_name  TEXT NOT NULL,
    data_version  TEXT NOT NULL,
    key_field     TEXT NOT NULL,
    key_type      TEXT NOT NULL CHECK (key_type IN ('integer', 'string')),
    record_count  INTEGER NOT NULL CHECK (record_count >= 0),
    content_hash  TEXT NOT NULL,
    UNIQUE (dataset_name, data_version),
    UNIQUE (content_id, dataset_name),
    UNIQUE (content_id, key_type)
) STRICT;

CREATE TABLE schemas (
    schema_hash TEXT PRIMARY KEY,
    schema_json BLOB NOT NULL
) STRICT;

CREATE TABLE release_datasets (
    release_id   TEXT NOT NULL REFERENCES releases(release_id),
    dataset_name TEXT NOT NULL,
    content_id   INTEGER NOT NULL,
    schema_hash  TEXT NOT NULL REFERENCES schemas(schema_hash),
    PRIMARY KEY (release_id, dataset_name),
    FOREIGN KEY (content_id, dataset_name)
        REFERENCES dataset_content(content_id, dataset_name)
) STRICT, WITHOUT ROWID;

CREATE TABLE records_int (
    content_id INTEGER NOT NULL,
    key_type   TEXT NOT NULL DEFAULT 'integer' CHECK (key_type = 'integer'),
    record_key INTEGER NOT NULL,
    record_json BLOB NOT NULL,
    published  INTEGER CHECK (published IN (0, 1)),
    PRIMARY KEY (content_id, record_key),
    FOREIGN KEY (content_id, key_type)
        REFERENCES dataset_content(content_id, key_type)
) STRICT, WITHOUT ROWID;

CREATE TABLE records_str (
    content_id INTEGER NOT NULL,
    key_type   TEXT NOT NULL DEFAULT 'string' CHECK (key_type = 'string'),
    record_key TEXT NOT NULL,
    record_json BLOB NOT NULL,
    published  INTEGER CHECK (published IN (0, 1)),
    PRIMARY KEY (content_id, record_key),
    FOREIGN KEY (content_id, key_type)
        REFERENCES dataset_content(content_id, key_type)
) STRICT, WITHOUT ROWID;

CREATE INDEX records_int_published ON records_int (content_id, published);
CREATE INDEX records_str_published ON records_str (content_id, published);
CREATE INDEX release_datasets_content ON release_datasets (content_id);
CREATE INDEX release_datasets_schema ON release_datasets (schema_hash);
```

- Store the original manifest and schema JSON bytes. Identify a schema by the
  SHA-256 hex digest of its bytes and verify byte equality before reusing a
  matching hash. Equivalent JSON with different bytes may be stored separately.
- Store a SHA-256 digest of the manifest bytes and a SHA-256 integrity digest
  for each dataset content at import. Define the latter over a deterministic,
  length-delimited encoding of dataset name, version, key metadata, count, and
  every `(typed key, record bytes, published value)` in key order. Rollback
  recomputes these digests and schema hashes, verifies manifest membership,
  metadata, record counts and key declarations, and rejects inconsistencies
  before switching current. Verify retained content before reusing it for sync.
  These checks detect accidental damage; they are not authentication against
  a party that can modify both the stored data and its digest.
- Store each full record as msgspec-encoded JSON bytes. The two record tables'
  composite foreign keys enforce agreement with the content's key type; their
  primary keys enforce unique keys within a dataset version. `published` is
  `1` or `0` for true or false when the schema declares `published`, and
  `NULL` when it does not.
- `release_datasets` maps every manifest table to its content and its
  release-specific schema. The application validates only schema details it
  relies on, including that the schema's `x-sde-key` and key type agree with
  `dataset_content` and whether/how `published` is indexed; it does not
  validate complete records against the JSON Schema. It also checks that table
  membership and record counts match the imported snapshot.
- With this schema, a changed key field or type, or a changed `published`
  declaration, for an existing dataset/data version is rejected explicitly.
  Supporting multiple index interpretations for the same content would require
  a separate design; do not overwrite the old index and invalidate historical
  releases.
- Complete staging and validation before the transaction that inserts the
  release and its membership and switches `current_release_id`. Perform
  rollback validation and pointer update in a consistent transaction; serialize
  writers and enforce foreign keys. Purge selected memberships and releases
  first, then unreferenced records, content, and schemas in one transaction;
  never delete content referenced by any retained release.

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
    rollback = db.rollback(release="20261201T110701Z")
    preview = db.purge_history(scope="newer", dry_run=True)
    # db.purge_history(scope="newer", dry_run=False)  # explicitly destructive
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
  added, changed, reused, and removed dataset names. Re-importing an identical
  release is a no-op. Syncing an already retained remote latest switches
  current to it when necessary; otherwise it is a no-op. Conflicting metadata
  for an existing release or different content for an existing dataset/data
  version is an error. An incompatible schema change for reused content is
  also an error. Report the dataset, affected release/data version, and reason
  in the exception and logs; the CLI diagnostic must recommend reinitializing
  the database from a complete download of the target release. A manifest is
  the authority for removed datasets.
- `freshness()` compares the local current manifest to a freshly fetched
  remote manifest without importing data. Report local/remote release IDs and
  builds and per-dataset `added`, `removed`, `changed`, or `unchanged` based
  on membership and data version. These statuses describe local-to-remote
  changes; they do not claim schema freshness when schemas have not been
  compared. Report an empty database explicitly, rather than as up to date.
- `rollback(*, release)` returns the previous and newly active release IDs;
  it does not delete history. It raises an explicit error if the requested
  target cannot be safely activated.
- `purge_history(*, scope, dry_run=True)` requires `scope` to be `older`,
  `newer`, or `all`, and reports release IDs and reclaimable content; the
  default is non-destructive. Explicitly document that upstream retention may
  make purged historical snapshots impossible to recover.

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
| `eve-sd download --to ./sde --tenant tranquility --release latest` | Download a complete release and schemas under the output root; refuse if `./sde/<release>` already exists. |
| `eve-sd db init --db ./sde.db --tenant tranquility` | Create an empty database; refuse an existing path. |
| `eve-sd db import --db ./sde.db --from ./sde/<release>` | Import a complete local release. |
| `eve-sd db sync --db ./sde.db` | Incrementally synchronize the latest release for the database tenant. |
| `eve-sd db rollback --db ./sde.db --release <id>` | Atomically activate an intact earlier local release; keep history. |
| `eve-sd db freshness --db ./sde.db` | Compare the local current release with remote latest; do not modify the DB. |
| `eve-sd db releases --db ./sde.db` | List retained local releases. |
| `eve-sd db release --db ./sde.db [--release <id>]` | Show a full stored manifest; default to current. |
| `eve-sd db datasets --db ./sde.db [--release <id>]` | List datasets and metadata for a snapshot. |
| `eve-sd db schema --db ./sde.db --dataset types [--release <id>]` | Show the stored JSON schema. |
| `eve-sd db count --db ./sde.db --dataset types [--release <id>]` | Count records. |
| `eve-sd db get --db ./sde.db --dataset types --key 587 [--release <id>]` | Fetch one record; parse the key according to the dataset schema. |
| `eve-sd db records --db ./sde.db --dataset types [--limit 100] [--offset 0] [--release <id>]` | Return ordered `(key, record)` pairs as a JSON array. |
| `eve-sd db purge --db ./sde.db --scope newer [--apply]` | Preview removing only releases newer than current; `--apply` executes it. `--scope older` or `--scope all` selects a different explicit scope. |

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
3. Implement release-aware queries, freshness, rollback, and
   preview/apply history purge. Add the CLI as a thin adapter around the API.
4. Remove obsolete archive/format/schema-report functionality and update
   README, in-app documentation, dependencies, and migration/rebuild guidance.
   Preserve only functionality consistent with the new scope.
5. Use mocked HTTP and small fixtures to cover: same-build distinct releases;
   unchanged versus changed data; reject different content for the same
   dataset/version; compatible schema-only changes and rejected incompatible
   key or `published` changes for reused content; added and removed datasets;
   string/integer keys; schema-absent publication indexing to NULL,
   true/false indexing when declared, and errors for missing or non-boolean
   values when declared;
   invalid schema or record values for key extraction and publication state,
   without requiring general JSON Schema compliance;
   default and historical queries; local import versus sync; failed and
   interrupted updates; malformed or incomplete input; idempotency; tenant
   mismatch; concurrent writers; rollback to a retained release, including
   changed, unchanged, added, and removed datasets; intact versus damaged
   target data; sync after rollback; and preview/apply purge in each scope with
   shared content. Verify rollback followed by `scope="newer"` keeps older
   history and that a failed rollback leaves current unchanged.
   Compare the complete current snapshot after an incremental sync to an
   independent full import of the same release: manifest, schemas, dataset
   membership, keys, and decoded records must match logically. Repeat the
   comparison after purging history. Exercise CLI/API parity, JSON output,
   exit statuses, and progress on stderr.
6. Test with Python 3.15 using focused pytest runs, then appropriate project
   lint/format checks. As an optional manual integration check, download a
   real full release, verify manifest/table/schema counts and representative
   key queries, sync again, and confirm unchanged datasets are not downloaded.
   Network-dependent integration checks must not be required for unit tests.
