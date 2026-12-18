# PROJECT-OVERVIEW.md

## Project Overview

`pfmsoft-eve-sd` provides a command-line interface and typed Python API for
downloading and using the EVE Online Static Data Export (SDE). The package can:

- discover tenants and retained releases from the SDE HTTP service;
- download complete, pinned release directories;
- keep tenant-bound release snapshots in SQLite or in a directory-backed file
  store;
- synchronize changed datasets from the network or from a complete offline
  download;
- query retained releases, with indexed key and publication filtering in
  SQLite and bounded-memory iteration in the file store; and
- generate TypedDict, frozen dataclass, or `msgspec.Struct` application models
  from stored schemas, then optionally exercise those models against stored
  records.

The current release is version `0.5.0`. It requires Python 3.15 or newer and is
distributed as a `uv_build` package in the `pfmsoft.eve_sd` namespace.

This is a single-package repository rather than a service. It does not run a
long-lived server or own a public remote database. Its public boundaries are
the `eve-sd` executable and the Python objects exported from `pfmsoft.eve_sd`.

## Repository URL

https://github.com/DonalChilde/pfmsoft-eve-sd

## Architecture and Key Files

### Public API and shared domain types

- `src/pfmsoft/eve_sd/__init__.py` is the package-level public API. It exports
  `SdeClient`, `SdeDatabase`, `SdeFileStore`, domain result and manifest types,
  manifest/schema parsers, model-generation contracts, and package exceptions.
- `models.py` defines the frozen dataclasses returned by discovery, download,
  import, query, freshness, rollback, and retention operations.
- `metadata.py` and `codecs.py` handle upstream manifest/schema parsing and
  record JSON encoding and decoding. Parsed manifests retain their complete raw
  object so unknown upstream fields survive.
- `errors.py` defines the domain exception hierarchy used by the Python API and
  translated into concise CLI errors.

### Remote download flow

`client.py` implements `SdeClient`. It lists service tenants and releases,
fetches and validates release manifests, and downloads all declared JSONL and
schema assets. Complete downloads are staged and atomically published under
a release-ID directory. Incremental storage syncs use the same client but
download only missing or changed JSONL dataset versions; schemas are fetched
for each release.

The client validates manifest-provided paths and HTTP(S) asset URLs, streams
assets in chunks, bounds concurrent downloads, and retries transient network,
408, 429, and 5xx failures. An injected `httpx2.Client` remains caller-owned.

### SQLite backend

`database/facade.py` exposes `SdeDatabase`, the primary connection-owning
facade. The implementation is split into focused modules:

- `sync.py` compares the remote latest manifest with stored content versions.
- `importer.py` streams records into a temporary SQLite staging database,
  validates index-key requirements and uniqueness, and atomically publishes a
  complete release snapshot.
- `queries.py` resolves current or retained releases and implements typed-key,
  count, publication-filter, full-read, and paged-read operations.
- `history.py` and `rollback.py` manage retained snapshots and the current
  release pointer.
- `freshness.py` delegates manifest-only comparisons to the shared freshness
  module.
- `database_schema.sql` defines format version 2.

The database is bound to one tenant in `database_settings`. Releases reference
deduplicated dataset content by `(dataset name, upstream data version)`.
Schemas are stored separately by hash, so a schema-only change can reuse
record content. Integer and string keys are kept in separate STRICT tables
with ordered primary keys; an optional `published` value is indexed when the
schema declares it. The schema stores record bodies as encoded JSON and the
original manifest and schema bytes for later integrity checks.

### File-store backend

`file_store/store.py` implements `SdeFileStore`. A store contains:

- `store.json` with its format version and tenant;
- `current.json` as the active-release pointer;
- `releases/<release-id>/` snapshots containing the upstream manifest, JSONL
  data, schemas, and local `store-manifest.json` metadata; and
- `.staging/` for in-progress release publication.

Release metadata records SHA-256 hashes and sizes for assets. Reused assets may
be referenced from an earlier release directory, so retained files are part of
the store's storage graph and must not be edited or removed. `verify()` checks
recorded asset integrity on demand. Ordinary iteration does not re-hash files.

The file store has no open database connection and is not a context manager.
Each `iter_records()` iterator owns its file handle and decodes one JSONL
record at a time. It provides sequential access rather than SQLite-style
indexing, paging, counting, or publication filtering.

### Model generation

`model_generation/` contains a source-agnostic generator shared by both local
backends:

- `schema.py` parses the supported schema subset and checks model naming.
- `render.py` renders TypedDict, dataclass, and msgspec packages as Python
  source.
- `generator.py` formats generated Python with Ruff and writes
  `eve_sde_<format>/models.py` and `converters.py`.
- `exercise.py` and `_worker.py` optionally read whole selected datasets,
  convert their records, compare normalized values, and write
  `model-exercise.json`.

TypedDict conversion is a static typing cast. Dataclass conversion performs
structural and enum-member checks. msgspec conversion validates values while
constructing generated models. None of these is a general JSON Schema validator.

### CLI

The package installs the `eve-sd` console script from
`pfmsoft.eve_sd.cli.main_typer:app`.

- `cli/main_typer.py` is the standalone wrapper. It resolves and initializes
  settings, creates the application directory and logs, and configures logging.
- `cli/__init__.py` builds the reusable Typer app. Embedding applications mount
  this app and retain responsibility for settings and logging.
- `cli/remote.py`, `download.py`, `db.py`, and `store.py` implement discovery,
  complete downloads, and backend-specific command groups.
- `cli/output.py` keeps JSON command results on stdout and progress or expected
  operational errors on stderr.

The main command groups are:

```text
eve-sd remote tenants|releases|release
eve-sd download
eve-sd db init|create|sync|freshness|releases|release|datasets|schema|models|\
         count|get|records|rollback|retain
eve-sd store init|create|sync|freshness|releases|release|datasets|schema|\
         models|rollback|verify
```

### Storage-independent helpers

`storage.py` validates release directories and provides atomic, no-replace
directory publication used for complete downloads and file stores. `freshness.py`
compares only release dataset membership and upstream versions. `settings.py`
resolves application paths and user configuration. `logging_config.py` creates
the standalone file and console log configuration.

### Tests and documentation

- `tests/pfmsoft/eve_sd/` mirrors the source package and covers the client,
  settings, CLI, database, file store, and model generator. External HTTP is
  mocked in maintained tests.
- `tests/dev/proof_scripts/` is not the primary maintained test suite.
- `README.md` is the end-user usage and Python API guide.
- `CHANGELOG.md` is the version history.
- `dev/docs/` contains maintained development and release workflow
  documentation. `dev/prompts/` and `dev/proof-scripts/` are historical or
  experimental material, not authoritative application documentation.
- `.github/workflows/ci.yaml` runs locked dependency installation, lint,
  formatting, tests, and distribution builds for pull requests to `dev` and
  `main`.

## Configuration and Runtime Paths

The standalone CLI resolves an application directory before initialization.
Selection precedence is:

1. `--application-directory PATH`;
1. `PFMSOFT_EVE_SD_APPLICATION_DIRECTORY` in the process environment;
1. the same variable read from `.env.dev` or `.env` in the current directory;
1. the platform-specific application directory returned by Typer.

The standalone CLI creates the selected directory, a `logs/` subdirectory,
and a commented `config.toml` copied from the packaged
`default_config.toml`. `get_settings()` validates settings without creating
files; `initialize_settings()` performs the standalone filesystem setup.

`config.toml` supports:

- `default_tenant`, defaulting to `"tranquility"`; and
- `log_level`, one of `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`,
  defaulting to `INFO`.

Explicit `--tenant` values override the configured default. Existing databases
and file stores remain bound to the tenant stored in their metadata. The
standalone SQLite default is `<application-directory>/sde_db.sqlite`.

The SDE root URL is fixed at `https://sde.evetech.net/` and is not a user
configuration setting. Requests identify the application with a generated
User-Agent. CLI `--version` exits before settings or logging initialization.

## Storage and Data Flow

There are two related workflows:

1. `SdeClient.download_release()` produces a complete offline release:

   ```text
   RELEASE_ID/
     RELEASE_ID-manifest.json
     data/DATASET.jsonl
     schemas/DATASET.schema.json
   ```

1. A database or file store syncs from either that complete local directory or
   the client's tenant-bound latest release. Offline sync validates that every
   declared data and schema file is present, but a downloaded directory does
   not encode its tenant.

For each new SQLite release, the importer reads and validates records needed
for indexing before opening the publication transaction. It reuses already
stored dataset versions without revalidating their incoming record contents,
then atomically updates release membership and the current-release pointer.
Queries resolve to the current snapshot unless a retained release is named.
Rollback changes the current snapshot without deleting history; database
retention keeps an inclusive ordered range and can garbage-collect unreferenced
dataset content and schemas.

For the file store, a staged snapshot copies only changed or new assets. Its
store manifest records references to new or reused assets, and the release
directory is published with a no-replace atomic rename before the current
pointer is updated. The file store keeps all published releases and has no
retention or garbage-collection command.

Freshness is deliberately metadata-only: it compares dataset membership and
upstream data versions, not schemas or record contents. Sync and storage reads
do not provide full JSON Schema validation. The model generators add
conversion-specific checks when they are invoked.

Both local backends reject releases older than the current release. After a
rollback, syncing can reactivate a newer retained release when its manifest
and schemas still match. File-store mutation should be treated as a
single-writer operation. Database operations coordinate writes through
SQLite transactions, but callers must coordinate retention with active queries.

## Key Dependencies

`pyproject.toml` is authoritative for dependency versions and Python support.
Important directly evidenced runtime dependencies include:

- `httpx2` for the HTTP client and mocked HTTP transports in tests.
- `msgspec` for typed settings/configuration, upstream wire decoding, JSON
  output, internal record encoding, metadata files, and msgspec model
  generation/exercise workflows.
- `Typer` for the standalone and embeddable CLI.
- `python-dotenv` for application-directory resolution from local dotenv
  files.
- `Ruff` for linting/formatting the project and formatting generated Python.
- `Jinja`, `whenever`, and `more-itertools` are declared runtime dependencies,
  though the reviewed main package paths do not directly import them.
- `mdformat`, `mdformat-gfm`, `PyYAML`, and `pfmsoft-eve-snippets` are also
  declared runtime dependencies; their runtime role is not evident in the
  current `src/pfmsoft/eve_sd` imports.

Development dependencies are `pytest`, `pytest-cov`, and `ruff`. Packaging uses
`uv_build`. The project uses `uv` lockfile-based workflows and configures
`exclude-newer = "1 week"` with an exception that permits current
`pfmsoft-eve-snippets` updates.

## Project-Specific Commands

Run commands from the repository root. Installing or synchronizing dependencies
is a package-changing operation, so review and request approval before it in
an agent-driven workflow.

```console
# Create the project environment and install locked project/dev dependencies.
uv sync

# Execute the CLI from the checkout.
uv run eve-sd --help
uv run eve-sd remote releases --tenant tranquility
uv run eve-sd db sync

# Test and code-quality checks used by AGENTS.md and CI.
uv run pytest
uv run pytest tests/pfmsoft/eve_sd/test_client.py
uv run ruff check
uv run ruff format --check

# Apply Python formatting.
uv run ruff format

# Build source and wheel distributions.
uv build
```

Pytest adds `--runslow` for slow-marked tests, although the current maintained
suite contains no `slow` marker. Coverage can be run with:

```console
uv run pytest --cov=src --cov-report=term-missing
```

The `justfile` also contains convenience targets such as `test`, `coverage`,
`ruff`, and `ci`, but some recipes and the `docs` recipe retain template-era
paths or call tools directly rather than through `uv`. Prefer the commands in
`AGENTS.md` and CI unless those recipes are being maintained.

Development is PR-based: feature and release-preparation branches merge into
`dev` with squash commits, and `dev` is promoted to `main` with a regular merge
commit. See `dev/docs/workflow.md` and `dev/scripts/readme.md` for the maintained
branch, release, tag, and publishing procedures.

## Development Notes

- Preserve the public facade in `pfmsoft.eve_sd.__init__` when adding API
  surface, and use typed, frozen result values rather than raw loosely typed
  wire objects at public boundaries.
- Keep upstream manifest `raw` data available. It preserves fields not yet
  modeled by eve-sd.
- Do not promise full JSON Schema validation from sync or query code. General
  model validation is format-dependent and occurs during generated conversion
  or explicit exercising.
- Treat SQLite publication, rollback, and retention as coordinated release
  operations. The format version is checked on open.
- Treat file-store files and release references as immutable. Use `verify()`
  after suspected corruption; it reports integrity problems but does not
  repair them.
- Maintain separate concerns for the reusable and standalone CLI. The reusable
  app must not initialize filesystem settings or configure logging.
- Keep JSON on stdout and progress/errors on stderr so command output remains
  machine-readable.
- Add maintained tests under the mirrored `tests/pfmsoft/eve_sd/` layout and
  mock network and other external dependencies.
- The pyproject Ruff policy enables Google-style pydocstyle checks. Public
  Python documentation should use Markdown in concise Google-style docstrings.
