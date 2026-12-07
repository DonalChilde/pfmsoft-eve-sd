# Organize SQLite database code into a subpackage

## Status and goal

Implementation is complete; validation evidence is recorded at the end.

Consolidate SQLite-specific code under `pfmsoft.eve_sd.database`, following the
[model-generation reorganization](organize-model-generation-package.md).
This establishes a clear implementation boundary before adding a
[file-backed store](add-file-backed-store.md).

This is a structural refactor, not a storage feature or database migration.
Preserve the database format, public API, CLI behavior, query results,
transaction guarantees, and model generation/exercising.

## Agreed scope

- Convert the existing `database` module into a flat `database` subpackage.
- Move the facade, queries, importer, synchronization, freshness, rollback,
  history retention, stored-date helper, and SQLite schema resource together.
- Keep all existing result types in the root `models.py`. Do not introduce
  `database/models.py` or decide future file-store contracts during this move.
- Preserve package-level imports and the existing `pfmsoft.eve_sd.database`
  imports of `SdeDatabase`, `DATABASE_VERSION`, and `load_database_schema`.
- Do not retain aliases or forwarding modules for the relocated helper modules.
- Keep model generation and exercising in their existing subpackage.
- Target Python 3.15 directly, without future annotation imports.
- Do not implement file-backed storage or reorganize unrelated subsystems.

## Proposed layout

```text
src/pfmsoft/eve_sd/
    __init__.py
    client.py
    codecs.py
    errors.py
    metadata.py
    models.py
    py.typed
    database/
        __init__.py
        facade.py
        queries.py
        importer.py
        sync.py
        freshness.py
        rollback.py
        history.py
        release_dates.py
        database_schema.sql
    model_generation/
        ...
```

Keep existing responsibilities and module names except for the former
`database.py`, which becomes `facade.py`. Do not split modules further or add
repository classes, factories, adapter layers, or backend-selection machinery.

### Module and resource moves

Former paths are recorded as historical context; destination links refer to
the current layout.

| Former file | Destination inside `database/` |
| --- | --- |
| `database.py` | [facade.py](../../src/pfmsoft/eve_sd/database/facade.py) |
| `queries.py` | [queries.py](../../src/pfmsoft/eve_sd/database/queries.py) |
| `importer.py` | [importer.py](../../src/pfmsoft/eve_sd/database/importer.py) |
| `sync.py` | [sync.py](../../src/pfmsoft/eve_sd/database/sync.py) |
| `freshness.py` | [freshness.py](../../src/pfmsoft/eve_sd/database/freshness.py) |
| `rollback.py` | [rollback.py](../../src/pfmsoft/eve_sd/database/rollback.py) |
| `history.py` | [history.py](../../src/pfmsoft/eve_sd/database/history.py) |
| `release_dates.py` | [release_dates.py](../../src/pfmsoft/eve_sd/database/release_dates.py) |
| `database_schema.sql` | [database_schema.sql](../../src/pfmsoft/eve_sd/database/database_schema.sql) |

### Why freshness belongs here for now

Freshness currently loads the active manifest with SQL and verifies its stored
hash and metadata before comparing it with remote latest. Its public operation
accepts `SdeDatabase`; it is not currently a backend-independent service.

Move the complete module, including its private pure comparison helper. Preserve
tenant checks, empty-database reporting, sorted dataset statuses, and the rule
that unchanged data versions do not imply matching schemas or record contents.
Freshness must remain non-mutating.

A future file store may need the same comparison algorithm. Extract shared
logic then, based on the actual second implementation; do not introduce a
generic store protocol or split freshness during this reorganization.

The same principle applies to import validation and synchronization: they
currently stage or publish SQLite data. Moving them does not make them a shared
file-store implementation.

### Why the date helper moves

`release_dates.py` currently serves queries, rollback, and history retention.
Its strict timestamp validation reports stored-release integrity failures.
Move it with those consumers; do not turn it into a general timestamp utility
or change date normalization and ordering.

## Public API and ownership

The new package's `__init__.py` should deliberately export exactly:

- `SdeDatabase`
- `DATABASE_VERSION`
- `load_database_schema`

Use an explicit `__all__`. These are canonical package exports, not a legacy
wrapper left at an obsolete implementation path.

Both existing imports remain valid and refer to the same class:

```python
from pfmsoft.eve_sd import SdeDatabase
from pfmsoft.eve_sd.database import SdeDatabase
```

Preserve all method signatures, overloads, return types, error behavior,
connection ownership, and context-manager behavior. Do not change CLI command
names or options. No new root-level exports are needed.

Keep the following outside the database package:

- [models.py](../../src/pfmsoft/eve_sd/models.py): all existing shared and
  database-facing dataclasses and aliases, including freshness, import,
  dataset/release, rollback, and retention results.
- [errors.py](../../src/pfmsoft/eve_sd/errors.py): the complete common exception
  hierarchy, including database errors.
- [client.py](../../src/pfmsoft/eve_sd/client.py),
  [metadata.py](../../src/pfmsoft/eve_sd/metadata.py), and
  [codecs.py](../../src/pfmsoft/eve_sd/codecs.py): remote access, upstream parsing,
  and existing serialization roles.
- [model_generation/](../../src/pfmsoft/eve_sd/model_generation): model contracts,
  schema parsing/rendering, exercising, and its worker.
- CLI composition, settings, logging, and the root typing marker.

Existing helper imports intentionally change, for example:

```text
pfmsoft.eve_sd.importer -> pfmsoft.eve_sd.database.importer
pfmsoft.eve_sd.freshness -> pfmsoft.eve_sd.database.freshness
```

This also applies to `from pfmsoft.eve_sd import importer`, currently used by
sync tests. Update callers instead of retaining root aliases, forwarding files,
or `sys.modules` entries. Do not promote helper functions into new public APIs.

## Dependency and initialization boundaries

```text
root API / CLI / model exercise worker
                    |
             database package API
                    |
                  facade
         /      /     |      \       \
    queries importer sync freshness rollback/history
         \                         /
               release_dates

facade -> model_generation package API
```

Internal imports must use the relocated modules. In particular:

- Sync imports `import_sync_release` from the relocated importer.
- Rollback/history import `verify_stored_release` from that importer.
- Queries/rollback/history use the relocated date helper.
- Annotation-only references to `SdeDatabase` stay behind `TYPE_CHECKING`.

The facade still delegates model generation through the model-generation
package API. Preserve the lazy exercise import there: the exercise engine
imports `SdeDatabase` at runtime, so eager imports would create a cycle.

Audit imports in the generator and exercise engine, but do not rewrite their
still-valid `pfmsoft.eve_sd.database` imports unnecessarily. The worker remains
`pfmsoft.eve_sd.model_generation._worker`; it does not move into this package.

## SQL resource and format invariants

Move the SQL file without changing its bytes. Update `load_database_schema()`
to anchor `importlib.resources.files()` at `pfmsoft.eve_sd.database` instead of
the root package.

- Preserve the UTF-8 loader and filename.
- Keep `DATABASE_VERSION` unchanged; currently it is `2`.
- Do not change DDL, indexes, persisted JSON, hashes, or SQLite pragmas.
- Existing databases must open without rebuilding or migrating.
- Preserve atomic publication, rollback, retention dry runs, garbage collection,
  and failure cleanup.
- Do not fall back to a source-tree path or retain a duplicate root SQL file.

The resource must work from a built distribution, not just an editable checkout.
Use existing packaging configuration unless a demonstrated packaging failure
requires a directly related adjustment.

## Tests and other references

Mirror the implementation ownership without redesigning fixtures:

| Former test | Destination inside `tests/pfmsoft/eve_sd/database/` |
| --- | --- |
| `test_database.py` | [test_facade.py](../../tests/pfmsoft/eve_sd/database/test_facade.py) |
| `test_database_queries.py` | [test_queries.py](../../tests/pfmsoft/eve_sd/database/test_queries.py) |
| `test_importer.py` | [test_importer.py](../../tests/pfmsoft/eve_sd/database/test_importer.py) |
| `test_sync.py` | [test_sync.py](../../tests/pfmsoft/eve_sd/database/test_sync.py) |
| `test_history.py` | [test_history.py](../../tests/pfmsoft/eve_sd/database/test_history.py) |

Freshness cases currently live in sync tests; rollback cases live in query
tests. Keep that coverage intact rather than adding separate suites merely
because the implementation modules move.

Update all cross-test imports of `_write_release` from the relocated query
tests, including both model-generation suites and proof-script tests.
Keep CLI, model-generation, and proof-script test files in their current
locations. Audit string-based monkeypatch targets as well as ordinary imports.

Update maintained source/test links and commands in the README, proof-script
documentation where affected, the
[exercise plan](exercise-generated-models.md), and the completed
[model-generation plan](organize-model-generation-package.md).
Preserve historical completion evidence; label old paths as historical rather
than rewriting unrelated prompts or generated proof output.

## Implementation sequence

1. **Capture the current baseline**
   - Start from the current worktree, including the model-generation refactor.
     Preserve existing staged changes; do not treat the older `HEAD` layout as
     the expected baseline.
   - Run the existing database/import/sync/history, model-generation, CLI, and
     proof-script tests at their current paths.
   - Capture SQL resource bytes and representative generated model files/report
     data for comparison, excluding variable timing values.
2. **Move implementation and resource together**
   - Create the package API, relocate all eight Python modules and the SQL file,
     and update imports and resource anchoring as one coordinated change.
   - Preserve root exports and all result-type definitions.
   - Do not leave duplicate implementations or commit a broken intermediate
     import/resource state.
3. **Move tests and update repository callers**
   - Update fixture imports, helper-module imports, monkeypatch targets, and
     maintained documentation.
   - Search active Python code and documentation for obsolete paths, excluding
     bytecode, historical prompts, and generated outputs.
4. **Validate and record completion**
   - Run the targeted checks below.
   - Record results in this plan and leave file-store design/implementation to
     its separate plan.

## Validation

After relocation, run the dependent suites together:

```bash
uv run pytest \
  tests/pfmsoft/eve_sd/database \
  tests/pfmsoft/eve_sd/model_generation \
  tests/pfmsoft/eve_sd/cli/test_db.py \
  tests/dev/proof_scripts/test_model_retrieval.py
```

Use focused red/green regression coverage for new risks:

- Root, database-package, and facade imports share the same class identity,
  including in a fresh interpreter.
- The relocated SQL resource initializes a usable database from the built
  distribution without relying on the checkout.

Reuse existing tests for queries, typed keys, converters, historical selection,
schema/content integrity, import/sync publication, freshness, rollback, retention,
error reporting, and overwrite/source-database safety. Keep external services
mocked; do not perform a live sync as acceptance testing.

Run Ruff lint/format and Pylance type/syntax checks on moved modules and affected
callers. Preserve the existing schema-only generation lazy-import regression.
Compare captured SQL/generated files byte-for-byte and stable exercise-report
fields/values against the pre-move baseline.

Build a wheel with existing tooling, offline and without installing dependencies
where available. Inspect it for all nine database-package Python files and the
relocated SQL resource, the unchanged model-generation worker, and root
`py.typed`. Confirm the former root implementation modules and SQL resource are
absent. Ask before any required package installation.

Smoke-test imports and database creation using code loaded from the wheel,
with an isolated output directory and no accidental source-tree import fallback.
Also open the existing development database without migration and run selected
dataset retrieval plus model generation/exercising for all three formats.
Use a unique directory under shared proof-output; do not overwrite prior runs.
A full-dataset performance matrix and new performance thresholds are unnecessary.

## Completion criteria

- SQLite implementation modules and their SQL resource are consolidated under
  one database subpackage.
- All result types and common errors remain at the root.
- Existing public database imports, methods, CLI output, and persisted format
  remain compatible.
- Schema loading works from the built wheel and existing databases open as-is.
- Generated model source and versioned report contracts remain unchanged.
- No old helper modules, resource copies, or compatibility shims remain.
- File-backed storage and shared backend abstractions remain separate work.

## Completion record

- Moved all eight implementation modules and the SQL resource, added the
  canonical package exports, and relocated the five test modules. Updated
  helper/fixture imports and maintained documentation without legacy shims.
- The pre-move baseline passed 166 tests. All 167 targeted tests passed after
  relocation, including the new fresh-interpreter class-identity regression.
  The existing SQL-resource test also checks the database package anchor.
- SQL bytes, root result types, common exceptions, and root exports are
  unchanged. All eight moved implementations have identical ASTs after
  excluding import changes and the intended resource-anchor adjustment;
  the complete `SdeDatabase` class AST is unchanged.
- All nine representative generated Python files matched the captured baseline
  byte-for-byte. Exercise-report fields and values matched apart from timings.
- Ruff lint/format and whitespace checks passed. Pylance checked the moved
  modules and affected test imports. Static analysis is not clean: diagnostics
  remain in preserved runtime-validation, SQLite `lastrowid`, private-access,
  and test-typing code (`reportUnnecessaryIsInstance`, `reportArgumentType`,
  `reportPrivateUsage`, and unknown-type reports). No unrelated typing fixes
  or suppressions were introduced.
- Built the wheel offline without build isolation or dependency installation.
  Verified all nine database-package Python files, byte-identical relocated SQL,
  the model-generation worker, and root `py.typed`; obsolete root modules and
  the root SQL resource are absent.
- Wheel-loaded code created and reopened a new database, then opened the
  development database without migration in query-only mode. Full `types`
  retrieval and single-record lookup succeeded; all 53,959 records passed
  exercising in each of dataclass, msgspec, and TypedDict formats. The
  [smoke report](../proof-scripts/proof-output/database-package-smoke-our849_3/models/model-exercise.json)
  remains in the ignored shared proof-output directory.
- Maintained documentation links resolve and active Python code contains no
  obsolete helper or query-fixture imports. File-backed storage remains
  separate follow-up work.
