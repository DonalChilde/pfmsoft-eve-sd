# Manage the application SDE database

## Goal

Allow every `eve-sd db` command to operate on the application-managed
database path from `EveSDSettings.sde_database_file` when `--db` is omitted,
while preserving explicit `--db PATH` behavior for user-provided databases.

## Proposed command behavior

- `eve-sd db init [--tenant ...]` initializes the managed database.
- `eve-sd db create ...` creates and seeds the managed database.
- Existing read, sync, freshness, rollback, retention, and model commands open
  the managed database when `--db` is omitted.
- Supplying `--db PATH` always overrides the managed path. Existing invocations
  remain valid and retain the same stdout, stderr, and exit behavior.
- The reusable CLI continues to read settings from the embedding host's root
  Typer context. It must not initialize settings or logging itself.
- A missing managed database for commands that open one remains an explicit
  error; only `init` and `create` create a database.

## Implementation steps

1. Add one shared CLI helper that resolves the effective database path:
   explicit `--db` first, otherwise `EveSDSettings` from the root Typer context
   under `SETTINGS_KEY`, then `settings.sde_database_file`. Validate missing or
   invalid context with a clear expected CLI error.
2. Change `DatabaseOption` from required `Path` to optional `Path`, retaining the
   `--db` name and help text. Add `typer.Context` to each database command and
   resolve the path before calling `SdeDatabase.init`, `.create`, or `.open`.
3. Keep database/facade behavior unchanged; path selection belongs in the CLI
   layer because `SdeDatabase` is intentionally path-agnostic.
4. Update all test fixtures constructing `EveSDSettings` to supply
   `sde_database_file` explicitly (keyword arguments preferred). The new
   required field already makes positional two-field construction invalid.
5. Add focused CLI tests covering:
   - managed `init` without `--db` uses the settings path;
   - managed `create`, `sync`, and representative query/model commands resolve
     the same managed path;
   - explicit `--db` overrides a different settings path;
   - an open-only command does not create a missing managed file;
   - standalone initialization and embedded host settings both work;
   - existing `--db` invocations and JSON/stdout/stderr behavior remain intact.
6. Add or strengthen settings tests for the derived
   `<application_directory>/sde_db.sqlite` path, including `expanduser` and
   directory initialization behavior already owned by `get_settings`.
7. Update README database examples and help wording to explain the managed
   default and explicit override. Keep existing explicit-path examples where
   they teach portability or automation.
8. Update the Unreleased changelog entry for the new default managed database
   behavior.

## Validation

- Run targeted settings and database CLI tests.
- Run `uv run ruff check` and `uv run ruff format --check` on changed Python
  files.
- Run the full `uv run pytest` suite if targeted checks pass.
- Do not install or remove packages; the plan needs no dependency changes.

## Acceptance criteria

- Every command under `db` works without `--db` using the application path.
- Every command still works with an explicit user-provided `--db`.
- Explicit path selection cannot silently fall back to the managed database.
- No database command creates a managed database unless it is `init` or
  `create`.
- Embedded use does not initialize standalone settings or logging.
