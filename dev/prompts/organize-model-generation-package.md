# Organize model generation into a subpackage

## Goal

Reduce the number of implementation modules at the top level of `eve_sd` by
grouping model generation and exercising into one cohesive subpackage.

This is a structural refactor, not a feature change. Preserve generated source,
database and CLI behavior, exercise reporting, and the existing package-level
public API.

Status: completed. Validation evidence is recorded at the end of this plan.

## Agreed scope

- Use `pfmsoft.eve_sd.model_generation` as the new subpackage.
- Move generation/exercise public option and result types with their
  implementation.
- Keep shared client, release, dataset, import, and database query types in
  the existing root `models.py`.
- Preserve supported imports from `pfmsoft.eve_sd`.
- Do not add compatibility shims at the old implementation-module paths.
- Do not reorganize other subsystems or implement file-backed storage.
- Target Python 3.15 directly; do not introduce future annotation imports.

## Proposed layout

```text
src/pfmsoft/eve_sd/
    __init__.py
    database.py
    errors.py
    models.py
    model_generation/
        __init__.py
        generator.py
        models.py
        schema.py
        render.py
        exercise.py
        _worker.py
```

Keep the package flat initially. Do not introduce separate schema, renderer,
format, verification, or benchmarking subpackages.

### Module moves

| Former module | Destination inside `model_generation/` |
| --- | --- |
| `model_generation.py` | [generator.py](../../src/pfmsoft/eve_sd/model_generation/generator.py) |
| `model_schema.py` | [schema.py](../../src/pfmsoft/eve_sd/model_generation/schema.py) |
| `model_render.py` | [render.py](../../src/pfmsoft/eve_sd/model_generation/render.py) |
| `model_exercise.py` | [exercise.py](../../src/pfmsoft/eve_sd/model_generation/exercise.py) |
| `_model_exercise_worker.py` | [_worker.py](../../src/pfmsoft/eve_sd/model_generation/_worker.py) |

Preserve functions, classes, and responsibilities within these modules. In
particular, do not split the exercise engine further during this move.

The existing `model_generation.py` becomes a directory-backed package. Its
`__init__.py` exposes the canonical `generate_models` function, allowing the
database facade to continue calling `model_generation.generate_models(...)`.
This is the package's real entry point, not a retained legacy wrapper module.

## Type ownership and public API

Move these definitions out of the shared
[models.py](../../src/pfmsoft/eve_sd/models.py) into
`model_generation/models.py`:

- `ModelFormat`
- `ModelExerciseOptions`
- `ModelExerciseFailure`
- `ModelExerciseTrial`
- `ModelExerciseSummary`
- `ModelExerciseReport`
- `ModelGenerationResult`

The new types module should depend only on the standard library. Keep the
schema parser's intermediate types, such as `ModelSchema` and `ModelField`,
in `schema.py`; they serve a different internal purpose.

Expose the generation types and `generate_models` deliberately through the
subpackage's `__init__.py`, with an explicit `__all__`. Do not export the parser,
renderers, worker protocol, normalization helpers, or exercise runner as new
public APIs.

Update the root [__init__.py](../../src/pfmsoft/eve_sd/__init__.py) to re-export
the same public type objects from their new owner. These imports remain valid:

```python
from pfmsoft.eve_sd import (
    ModelExerciseError,
    ModelExerciseOptions,
    ModelExerciseReport,
    ModelFormat,
    ModelGenerationResult,
    SdeDatabase,
)
```

Do not duplicate the dataclasses or aliases. A type imported through the root
package must be the same object as the type imported through the subpackage.

### What stays outside model generation

- [models.py](../../src/pfmsoft/eve_sd/models.py) retains shared types such as
  `DatasetSummary`, `ReleaseManifest`, `ImportSummary`, and `KeyType`.
- [errors.py](../../src/pfmsoft/eve_sd/errors.py) remains the common exception
  hierarchy, including `ModelExerciseError`.
- [facade.py](../../src/pfmsoft/eve_sd/database/facade.py) remains the public
  database facade; its `generate_models()` signature and behavior do not change.
  Its location follows the subsequent
  [database reorganization](organize-database-package.md).
- CLI command composition and the executable entry point do not move.
- The database schema resource belongs to the database package; `py.typed`
  remains at the root.

The root `errors.py` type-checking imports must point to the relocated report
and generation-result types.

### Intentional import-path changes

Direct imports from `model_schema`, `model_render`, `model_exercise`, and
`_model_exercise_worker` change to the new locations. Generation-specific types
are no longer defined or re-exported by the root `models` module.

Update all repository callers and document these direct-module import changes.
Do not leave forwarding files, legacy re-exports in `models.py`, or `sys.modules`
aliases. Existing external direct imports, or pickles relying on the old class
module paths, would require migration; preserving those paths is not part of
this refactor.

## Dependency and initialization boundaries

Use the following dependency direction:

```text
root public API / database facade / CLI
                    |
          model_generation package API
                    |
                 generator
                 /       \
          schema/render   exercise (loaded only when requested)
                              |
                       isolated _worker
```

`model_generation.models` is a leaf dependency shared by these modules. The
exercise runner additionally uses the existing database facade and shared root
metadata types; it is not a new storage abstraction.

Preserve the current lazy import of exercising inside `generate_models()`.
Neither the subpackage's `__init__.py` nor the generator should eagerly import
the exercise engine or worker. This matters because the exercise engine imports
the database facade at runtime, while the database facade imports generation.

Keep database references used only for annotations behind `TYPE_CHECKING`.
Do not solve a circular import by introducing a new abstraction, broad import
fallback, or compatibility shim.

## Update every kind of reference

The migration must cover more than Python import statements:

- Database facade imports and delegation.
- Root package public re-exports.
- CLI imports of generation types.
- The exception class's type-checking imports.
- Imports between generation, rendering, parsing, exercising, and the worker.
- The subprocess entry-point string:

  ```text
  pfmsoft.eve_sd._model_exercise_worker
      -> pfmsoft.eve_sd.model_generation._worker
  ```

- Test imports and string-based monkeypatch targets.
- Cross-test imports of the generation fixture and sample schemas.
- The proof script's `ModelFormat` import.
- Active documentation links to moved modules, especially the
  [exercise plan](exercise-generated-models.md).

Use semantic references for symbol callers and a targeted text search for
module paths, subprocess strings, monkeypatch targets, and documentation links.
Exclude historical generated output and bytecode from replacement.

Do not rewrite historical prompts merely to remove every old path from text.
Update maintained references or label historical context as such.

## Test layout

Mirror the new source ownership:

```text
tests/pfmsoft/eve_sd/
    model_generation/
        test_generator.py
        test_exercise.py
    cli/
        test_db.py
    test_database_queries.py
```

Move the former `test_model_generation.py` to
[test_generator.py](../../tests/pfmsoft/eve_sd/model_generation/test_generator.py)
and `test_model_exercise.py` to
[test_exercise.py](../../tests/pfmsoft/eve_sd/model_generation/test_exercise.py).

Preserve existing test cases and fixture behavior. Update the existing
cross-test imports rather than also redesigning fixture ownership. Do not split
parser and renderer tests into additional files in this first refactor.

Keep database, CLI, and proof-script tests in their existing locations.

## Migration sequence

1. **Capture the baseline**
   - Run the focused generation, exercising, database-query, CLI, and proof tests.
   - Capture generated Python files for a small representative release in a
     temporary directory for byte-for-byte comparison after the move.
   - Record the existing report field/schema shape, excluding timings and
     environment-specific paths from value comparisons.
2. **Move implementation and contracts together**
   - Convert the module to the proposed subpackage.
   - Move the generation-specific types and update internal/shared imports.
   - Define the subpackage's small canonical API and preserve root exports.
   - Update the worker command string in the same coherent change.
   - Do not leave an intermediate committed state with two definitions of a type
     or an entry point referring to a removed worker.
3. **Move tests and update callers**
   - Update test paths, cross-test imports, and monkeypatch targets.
   - Update the CLI, proof script, exception annotations, and maintained docs.
   - Search for stale references to the removed implementation modules.
4. **Validate the new layout**
   - Run the targeted tests and checks below.
   - Compare generated files against the captured baseline.
   - Confirm ordinary generation still avoids the exercise engine and worker.
   - Confirm real subprocess exercising succeeds under the new worker path.
5. **Record completion**
   - Document the canonical imports and intentional direct-module changes.
   - Record validation results in this plan.
   - Leave the file-backed-store plan independent of this reorganization.

Moving source, contracts, entry points, and their callers is one coordinated
migration; the numbered steps are not permission to leave broken imports between
commits.

## Validation

Run the relocated generation/exercise tests with the existing dependent tests:

```bash
uv run pytest \
  tests/pfmsoft/eve_sd/model_generation \
  tests/pfmsoft/eve_sd/database/test_queries.py \
  tests/pfmsoft/eve_sd/cli/test_db.py \
  tests/dev/proof_scripts/test_model_retrieval.py
```

Add only focused regression coverage for risks introduced by the move:

- Root and subpackage exports refer to the same generation types.
- Existing public database and CLI generation APIs remain usable.
- The relocated worker can be launched as a module in a real subprocess.
- Repeated generation/exercising retains import isolation and stale-package
  detection.
- Schema-only generation does not eagerly load the exercise engine.

Reuse existing behavioral tests for conversion correctness, failure collection,
report persistence, overwrite protection, and source-database safety.

Run Ruff and type/syntax checks on moved modules and updated callers. Build the
wheel using the existing project tooling and inspect it for the new package,
worker, typing marker, and database schema resource; old implementation modules
must not remain in the wheel. No dependency or build-configuration changes are
expected. Obtain approval before any required package installation.

A selected-dataset smoke run against the development database is sufficient for
manual acceptance. There is no need to rerun the full performance matrix or add
timing thresholds for a package-layout refactor.

## Completion criteria

- Five related root implementation files are consolidated into one subpackage.
- Generation/exercise contracts live beside their owning code.
- The root public API and database/CLI behavior remain stable.
- Generated Python files remain byte-for-byte equivalent for the same inputs.
- Worker requests and versioned report JSON retain their existing fields.
- The real worker starts through its new module path.
- No old implementation files or compatibility shims remain.
- Other subsystems and file-backed functionality remain out of scope.

## Completion record

- Moved the five implementation modules, extracted the seven generation types,
  and relocated tests as planned. Updated callers, monkeypatch targets, the
  subprocess module name, and maintained documentation without legacy shims.
- All 124 targeted tests passed, including new checks for public type identity
  and schema-only generation leaving the exercise engine and worker unloaded.
- All nine generated Python files matched the pre-move representative baseline
  byte-for-byte. Report structure and values matched, excluding timing values.
- Ruff lint/format and whitespace checks passed. Pylance found no errors or
  warnings in moved modules and updated callers; existing unused-argument hints
  remain unchanged.
- Built a wheel offline without build isolation or dependency installation.
  Verified all seven subpackage modules, `py.typed`, and SQL resources were
  included, with no former root implementation modules.
- Ran generation and real subprocess exercising from the wheel against the
  development SQLite database: all 53,959 `types` records passed in each of
  dataclass, msgspec, and TypedDict formats. The
  [smoke report](../proof-scripts/proof-output/model-package-smoke-htqf9v3w/model-exercise.json)
  remains in the ignored shared proof-output directory.
- File-backed storage remains a separate follow-up; no other subsystem was
  reorganized.
