# Get started

The examples use a POSIX-compatible shell. Remote discovery and sync require
network access; storage commands create local files and need fresh, writable
paths. Replace uppercase placeholders with values from your own release.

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

**Model output safety:** Version 0.6.2 includes the overwrite fix. Published
version 0.6.1 may write through symbolic-link directories and, with
`--overwrite`, modify symbolic-link or hard-link targets. For 0.6.1 or Git
revisions without the fix, use a new, empty output directory with no symbolic
links in its path and omit `--overwrite`. A source checkout can report 0.6.1
with or without the fix, so that version number alone does not establish which
behavior it has.

Or run it from a source checkout:

```bash
git clone https://github.com/DonalChilde/pfmsoft-eve-sd.git
cd pfmsoft-eve-sd
uv sync
uv run eve-sd --help
```

## Choose a storage backend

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
Model exercising performs additional conversion and value checks, but no
generated model format is a full JSON Schema validator.

Discover the available tenants and releases:

```bash
eve-sd remote tenants
eve-sd remote releases --tenant tranquility
eve-sd remote release --release latest
```

`tranquility` is the default tenant and `latest` is the default remote release.
Choose one of the following workflows; both bind their storage to a tenant.

## SQLite: indexed queries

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

The commands return JSON; `datasets` lists the available datasets and `get`
returns the selected record if it exists. A missing record is reported as an
error. The initial sync may download substantial data.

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
`PFMSOFT_EVE_SD_APPLICATION_DIRECTORY`; see [Output and settings](operations.md#output-and-settings).

Each database is bound to the tenant chosen at initialization. Alternatively,
with a fresh managed database path, create and seed it in one operation:

```bash
eve-sd db create --tenant tranquility --download
```

For an alternative set of fresh paths, pass `--db PATH` to any `db` command
to create or work with a user-supplied file:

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
does not compare schemas. See [Query SQLite data](storage.md#query-sqlite-data) and
[Manage release history](operations.md#manage-release-history) for more operations.

## File store: sequential reads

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
[file-store Python API](api.md#file-store-python-api) also provides asset paths and
record iterators. The file store does not offer indexed queries, record counts,
publication filtering, paging, or range retention.
