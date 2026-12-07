# Align storage CLI language and support offline sync

## Status and goal

The lifecycle, offline sync, retained-release, import removal, and offline
freshness decisions are approved; implementation has not started. Public API
changes are approved. Use `sync`, not `import`, for CLI updates, and align
Python API language with the CLI where the operations have the same meaning.

Make the `db` and `store` command groups use the same language for the same
operations, and let either backend synchronize from a complete, previously
downloaded release without network access. Preserve meaningful differences
between indexed SQLite storage and sequential JSONL storage; do not create
commands that imply capabilities a backend does not have.

Both backends can be used through Python as well as the CLI. Keep the existing
storage formats and incremental remote sync behavior unless a change is
explicitly called out below. This project is in active development: document
intentional CLI and Python API changes, and do not add compatibility shims.

## Current inventory

Evidence: [database CLI](../../src/pfmsoft/eve_sd/cli/db.py),
[file-store CLI](../../src/pfmsoft/eve_sd/cli/store.py),
[shared model CLI adapter](../../src/pfmsoft/eve_sd/cli/model_generation.py),
[database importer](../../src/pfmsoft/eve_sd/database/importer.py),
[database sync](../../src/pfmsoft/eve_sd/database/sync.py), and
[file store](../../src/pfmsoft/eve_sd/file_store/store.py).

| Operation                | `db` today                                      | `store` today                                          | Mismatch or constraint                                                                                                    |
| ------------------------ | ----------------------------------------------- | ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| Empty initialization     | `init --db PATH`                                | Python `SdeFileStore.create()` only                    | CLI creation language and initial state differ.                                                                           |
| Create and seed          | `init`, then `sync` or `import`                 | `create --store PATH --download` or `--from DIR`       | File-store create stages a seeded store before publishing; database CLI has no equivalent.                                |
| Remote sync              | `sync --db PATH`                                | `sync --store PATH`                                    | Both fetch latest; database CLI omits progress, store CLI shows it on stderr.                                             |
| Offline update           | `import --db PATH --from DIR`                   | Python `import_release(DIR)`; CLI `create --from` only | Neither CLI has `sync --from` for both existing backends. Full import is not the same implementation as incremental sync. |
| Inspect local metadata   | `releases`, `release`, `datasets`, `schema`     | Python methods, no CLI commands                        | Both expose equivalent release/schema operations; dataset summaries differ.                                               |
| Compare freshness        | `freshness` against remote latest               | No equivalent                                          | A manifest comparison can apply to either backend; it is not content verification.                                        |
| Roll back                | `rollback --release ID`                         | Python `rollback(release=ID)`                          | Both can select an earlier retained release; return values differ.                                                        |
| Generate/exercise models | `models`                                        | `models`                                               | Already aligned through the shared CLI adapter.                                                                           |
| Indexed queries          | `count`, `get`, `records`                       | No indexed equivalents                                 | Do not imply that file-store scans are indexed lookups or SQLite paging.                                                  |
| Integrity and cleanup    | `retain` previews or applies database retention | `verify` checks file-store digests                     | These are backend-specific operations, not interchangeable equivalents.                                                   |

`--db` and `--store` clearly identify different storage paths. Shared options
already include `--release`, `--dataset`, `--to`, `--format`, `--overwrite`,
`--exercise`, `--exercise-repeat`, and `--indent`. Keep these meanings aligned.
Root `download` downloads a **complete release directory**; it is neither a
database nor a file store.

### Existing import/sync differences that affect the design

- Database `import_release()` requires the complete download and parses its
  JSONL records even when stored versions will ultimately be reused. It checks
  keys, publication values, and uniqueness; it can accept an identical
  already-imported release without reactivating an older retained release.
- Database remote sync downloads JSONL only for dataset/version pairs absent
  anywhere in the database; it fetches all schemas. It can reactivate a
  previously retained remote-latest release after rollback.
- File-store `import_release()` requires and copies all files and rejects an
  already-retained release ID. It parses schemas and hashes assets, but does
  not parse each record.
- File-store remote sync reuses unchanged data from the **current** release,
  downloads all schemas, reuses identical schema assets, and does not re-hash
  unchanged data. Current-latest is a manifest-checked no-op; an existing
  non-current release currently causes an error.
- A download does not identify its tenant. Local paths cannot establish that
  they match the target store's tenant, whereas online sync can check its
  client tenant.

## Recommended CLI contract

These are planned commands, not current behavior. Keep `db` and `store` as
distinct groups and keep `--db` versus `--store` for the different path types.

### Initialization and one-step creation

Make `init` mean **create an empty, tenant-bound storage target** for both
backends. Keep existing `db init`; add `store init`. Both refuse an existing
path and create missing parent directories.

Make `create` mean **create and seed a new target as one operation** for both
backends. Keep the existing seeded `store create` contract; add `db create`
with the same source options:

```text
eve-sd db init --db ./data/sde.db --tenant tranquility
eve-sd store init --store ./data/sde-store --tenant tranquility

eve-sd db create --db ./data/sde.db --tenant tranquility --download
eve-sd store create --store ./data/sde-store --tenant tranquility --download
eve-sd db create --db ./data/sde.db --tenant tranquility --from ./downloads/ID
eve-sd store create --store ./data/sde-store --tenant tranquility --from ./downloads/ID
```

For `create`, require exactly one of `--download` (latest for the selected
tenant) and `--from DIR` (complete local release). Validate the destination
and arguments before expensive work. Stage a fully initialized target under
the destination's parent and publish only after the first release is usable.
On failure or destination conflict, do not expose a partial target or overwrite
an existing path. Close and checkpoint the staged SQLite database and handle
sidecars before publication. Use a no-clobber publication approach appropriate
to each platform; test an existing path and a destination appearing during
publication rather than relying on a check followed by an overwriting rename.
Clean up only operation-owned staging. Keep the file-store equivalent of its
existing staged create guarantee.

`init` plus `sync` remains useful for an explicitly empty target. Explain that
a failed later sync leaves that target empty; this differs intentionally from
the atomic one-step `create`.

### Synchronization: online or offline

Use the same `sync` language for both:

```text
eve-sd db sync --db ./data/sde.db
eve-sd store sync --store ./data/sde-store
eve-sd db sync --db ./data/sde.db --from ./downloads/ID
eve-sd store sync --store ./data/sde-store --from ./downloads/ID
```

Without `--from`, fetch the remote latest release for the target tenant.
With `--from`, use the named local release, make **no HTTP requests or client
construction**, and do not claim it is remote latest. `--from` is a directory,
not a stdin stream. Warn on stderr that the source tenant cannot be verified;
stdout remains the `ImportSummary` JSON result. Reject missing, malformed, or
unsafe source paths explicitly.

Accept only a complete download layout for a user-supplied
directory: matching directory/manifest release ID, manifest, and every
declared schema and JSONL file. Validate presence and safe paths even for
files whose content can be reused. Do not treat a partial internal remote-sync
staging directory as a valid public download. Extra unrelated files need not be
imported. Reject a missing or non-regular required asset without silently
falling back to the network.

Offline sync should reuse target content for unchanged dataset versions when
safe, rather than copying/parsing all unchanged records. This is a new
incremental operation, not a simple alias for the existing full
`import_release()` methods. For SQLite, reuse existing indexed content and
enforce schema/index compatibility; for the file store, reuse validated
existing asset references and store changed schemas/data. A matching upstream
version is authoritative for reuse: do not claim that incoming bytes or
reused records were verified. Document that file-store `verify` is a separate
on-demand integrity check and is not publisher authentication. No full JSON
Schema validation is implied.

Publish only after required inputs and newly ingested assets are validated.
Preserve the previous pointer and visible history on failures, including schema
incompatibility, invalid new records, missing assets, or I/O errors. Do not
silently downgrade to an older release; use explicit `rollback` instead.

### Repeat and retained-release policy

Specify this policy for both remote and local sync, rather than inheriting
the current divergent importer behaviors:

1. If the selected release is current, validate its identity and required
   metadata; matching input is a no-op with a normal change summary.
2. If it is already retained and newer than current, verify the retained
   snapshot's manifest and relevant schema metadata match the selected source,
   then atomically reactivate it. This supports sync after a rollback without
   overwriting retained assets.
3. If an ID conflicts with existing metadata, fail explicitly. If the selected
   release is older than current, fail and direct the user to rollback.
4. Do not silently re-hash all unchanged records merely to claim identical
   data. Make the metadata-versus-content verification boundary explicit.

Define identity and conflict checks precisely when implementing: include raw
manifest identity, dataset membership/versions, and schema identity, and
preserve each backend's integrity rules. The file store must gain safe
reactivation of a retained release; the database already supports it for
remote sync. Checking selected remote schemas even for a current file-store
release intentionally adds requests to its existing manifest-only no-op.
The existing file-store publication sequence renames the release before
updating the pointer; handling a pointer-write failure without exposing an
orphan release needs particular attention. A source may be complete yet have
altered JSONL bytes for an
unchanged upstream version; explicitly document that version-based reuse does
not detect this unless an appropriate separate integrity check is performed.

### Use `sync`, not `import`, in the CLI

Make `sync --from DIR` the CLI entry point for updating an existing target
from a download. Remove `db import`; do not add `store import` or a
compatibility alias. The old database command fully parses a complete import
and has different repeated-release behavior, so document the validation
trade-off and replacement command.

### Metadata, rollback, and backend-specific commands

Add file-store `releases`, `release`, `datasets`, and `schema` CLI commands
using the same options and selection semantics as their database counterparts.
The release manifest and release summary shapes should match. Dataset results
should expose real backend metadata: SQLite has indexed `record_count`;
file-store summaries do not. Do not fabricate counts or null placeholders just
to force identical JSON. Document shared and backend-specific fields.

Add `store rollback --store PATH --release ID`. Align its Python return value
and CLI success output with the database's `RollbackResult` containing the
previous and current release IDs. Verify the target under the file store's
actual integrity policy and document what was and was not checked.

Add `store freshness` as the same metadata-only dataset-version comparison as
`db freshness`. Support `--from DIR` on **both** commands for an offline
comparison against the manifest in a downloaded release directory; without
it, compare against remote latest. A local comparison requires a valid manifest
whose release ID matches the directory name, but does not read or require the
dataset and schema assets: it is a metadata comparison, not a sync. Do not
construct an HTTP client or access the network for `--from`; warn on stderr
that the download's tenant cannot be verified.

Change the shared `FreshnessReport` fields `remote_release_id` and
`remote_build_number` to source-neutral `target_release_id` and
`target_build_number`, retaining the local fields and dataset statuses. Both
CLI commands emit that report. Document this intentional API and JSON output
change. Freshness must not mutate storage, verify record contents, or claim
schema equality.

```text
eve-sd db freshness --db ./data/sde.db --from ./downloads/ID
eve-sd store freshness --store ./data/sde-store --from ./downloads/ID
```

Keep `db count`, `get`, `records`, and `retain` database-specific. Keep
`store verify` file-store-specific: the database does not record equivalent
asset hashes, and neither operation is an authenticity check. Do not add a
fake file-store `records` command with SQLite pagination semantics. A future
JSONL streaming command can be designed separately if wanted.

## Recommended Python API alignment

Provide the same lifecycle names and source selection for `SdeDatabase` and
`SdeFileStore`, without pretending their query APIs or resource lifetimes are
identical:

```python
from pathlib import Path

from pfmsoft.eve_sd import SdeClient, SdeDatabase, SdeFileStore

# Empty initialization, followed by an offline sync.
with SdeDatabase.init(Path("sde.db"), tenant="tranquility") as database:
    summary = database.sync(Path("downloads/ID"))

store = SdeFileStore.init(Path("sde-store"), tenant="tranquility")
summary = store.sync(Path("downloads/ID"))

# Seed at creation; the caller owns and closes the client.
with SdeClient(tenant="tranquility") as client:
    with SdeDatabase.create(Path("new.db"), tenant="tranquility", source=client):
        pass
    store = SdeFileStore.create(Path("new-store"), tenant="tranquility", source=client)
```

- Rename the existing empty-target class methods from `create()` to `init()`;
  use `create(path, *, tenant, source)` for the staged, seeded operation on
  both classes. `source` is a `Path` for a complete local release or an
  `SdeClient` for remote latest. `create` returns the usable new backend, with
  SQLite's connection opened at the final path. Apply the same no-clobber
  and failure guarantees as the CLI, not just when called from the CLI.
- Make `sync(source, *, progress=None)` accept the same `Path | SdeClient`
  source on both classes and return `ImportSummary` for either mode. A path
  does not create a client or access the network; an explicit client uses
  remote latest and must match the target tenant. The caller owns the client.
  Keep progress optional and meaningful only for online downloads. Reject
  invalid source types explicitly.
- Both local modes rely on the caller to choose a download matching the
  tenant; document that the download itself cannot establish tenant identity.
  The CLI is responsible for emitting its warning.
- Remove the public `import_release()` methods rather than retaining them as
  aliases. An empty target sync ingests the complete release; a non-empty
  target sync incrementally reuses unchanged content. SQLite no longer parses
  incoming records for unchanged versions merely because the source is
  offline. Document this validation trade-off; keep internal ingestion
  primitives only where needed for the new sync implementation.
- Align `rollback(release=...)` on the existing `RollbackResult` for both
  classes. Keep backend-specific dataset summary fields, iterators, indexed
  queries, integrity guarantees, and connection management as they are.
- Provide `freshness(source)` on both classes, accepting the same
  `Path | SdeClient` source choice as sync and returning the source-neutral
  `FreshnessReport`. A local source reads release metadata only and never
  accesses the network; callers own any client passed for remote comparison.
- Update all Python call sites, docstrings, examples, and tests for the
  intentional `create()`, import removal, freshness, and rollback changes.
  Positional existing
  `sync(client)` calls continue to have the same source meaning; no deprecated
  aliases or overloads solely for compatibility.

The examples are proposed API usage, not currently executable code. API
signatures may be refined during implementation to preserve clear typing and
resource ownership, but the operation names and source behavior should match.

## Implementation outline

1. Add focused failing tests for source selection, CLI command parity, error
   channels, no-overwrite publication, and offline behavior. Follow the
   project's red/green workflow and mock external services.
2. Factor shared source selection and CLI output handling only where it
   removes demonstrated duplication. Reuse the existing model CLI adapter,
   metadata parsers, and backend-specific staging/publication mechanisms.
   Avoid a new generic storage abstraction solely for naming parity.
3. Implement aligned Python `init`, seeded `create`, `sync`, and `freshness`
   operations. Refactor common staging/reuse logic where necessary. Remove
   public `import_release()` methods and update existing callers instead of
   adding shims.
4. Add matching CLI initialization/create/sync commands, metadata inspection,
   rollback, and online/offline freshness.
5. Update CLI help, README examples, API documentation, and command/migration
   notes. Explain local-source tenant trust and the difference between
   `create`, `init`, and `sync`, including the changed validation behavior.
6. Run focused CLI and backend tests, formatting/lint, and type diagnostics;
   verify representative local commands against a small fixture without a
   live service. Do not install dependencies unless required and approved.

## Validation and acceptance

- The same command verb and common options mean the same thing for both
  backends; backend-specific paths, output fields, and guarantees remain clear.
- Python `init`, `create`, `sync`, `freshness`, and `rollback` have
  corresponding meanings on both classes; online clients remain caller-owned,
  and offline operations never construct clients. Update all affected callers
  and verify both APIs and CLIs, including direct API failure and publication
  behavior.
- Both empty initialization and staged seeded creation work for both backends;
  seeded creation supports online and offline sources. Invalid combinations,
  unavailable assets, destination conflicts, and simulated publication
  failures leave no partial newly created target.
- Offline sync uses a complete fixture and succeeds with network/client
  construction forbidden. Cover empty targets, changed and unchanged datasets,
  schema-only changes, additions/removals, and meaningful `ImportSummary`
  results. Verify unchanged content is actually reused.
- Cover malformed manifests, mismatched directory names, missing JSONL or
  schemas including unchanged datasets, unsafe paths, bad new records, schema
  incompatibility, and publication failures. A failure never changes the
  previous current release or corrupts retained releases.
- Cover repeated current sync, same-ID conflicts, newer retained release
  reactivation after rollback, and rejection of older releases on both
  backends. Verify the stated metadata checks; do not represent a no-op as
  verification of all stored record bytes.
- Test file-store metadata commands and rollback against empty, current,
  historical, missing, and corrupt snapshots; compare common output fields
  against database commands without asserting fabricated backend-only fields.
- Test remote and local freshness comparisons, an empty target, source-neutral
  output, missing or invalid manifests, no mutation, and no network for local
  input. Confirm local freshness needs no dataset files and schema changes are
  not misrepresented as data-version changes.
- Preserve stdout for JSON and stderr for warnings/progress/errors; exercise
  `--indent`, invalid arguments, and nonzero failure exit codes. Verify the
  existing `db models` and `store models` workflows are unchanged.
