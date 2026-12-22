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

### Quickstart

With network access and a fresh application directory, create and sync an
indexed database, then list its datasets:

```bash
eve-sd --application-directory ./eve-sd-app db init --tenant tranquility
eve-sd --application-directory ./eve-sd-app db sync
eve-sd --application-directory ./eve-sd-app db datasets
```

The commands create files in `./eve-sd-app`; sync downloads the latest release.
Results are JSON on stdout and progress or errors go to stderr. For a file
store, offline sync, Python examples, and prerequisites, see the
[getting-started guide](docs/getting-started.md).

## Documentation

- [Download and offline sync](docs/releases.md)
- [SQLite queries](docs/storage.md)
- [Model generation and exercise](docs/models.md)
- [Operations, settings, and release history](docs/operations.md)
- [CLI reference](docs/cli.md)
- [Python API](docs/api.md)
- [Troubleshooting and documentation development](docs/troubleshooting.md)

Documentation source and the Zensical configuration are in this repository;
the configured site URL does not imply a deployed site.

## Development

Dependencies are managed with `uv`. See [pyproject.toml](pyproject.toml) and
the [contributor workflow](dev/docs/workflow.md).

## License and changelog

MIT License; see [LICENSE](LICENSE). See [CHANGELOG.md](CHANGELOG.md) for
version history.
