# Exercise generated models against the database

## Implementation status

Implemented for database-backed generation:

- `ModelExerciseOptions(repeats=...)` enables isolated full-dataset exercising.
- Both generated modules' release metadata and the database schema identities
  are checked before using their converters.
- Typed trial results, complete-trial median summaries, and collected failures
  are returned and persisted in `model-exercise.json`.
- `ModelExerciseError.report` and `.result` expose completed failure diagnostics
  while preserving generated packages.
- `eve-sd db models --exercise [--exercise-repeat N]` exposes the same workflow.
- Ordinary generation remains schema-only; file-backed work remains deferred.

Acceptance used release `20261202T110648Z`: all 104 datasets and 679,118 records
per format/trial passed in all three formats over two trials (624 comparisons).
The persisted report's schema identities and result counts were checked.
All 122 focused tests passed, covering generation, exercising, CLI commands,
database queries, and the original proof script.

## Goal

Optionally exercise generated models immediately after generation, using the
same database, release, schemas, datasets, and formats used to generate them.
This plan covers existing SDE databases only.

Exercise means:

1. Retrieve every record in each selected dataset without conversion.
2. Retrieve every record using each selected format's generated converter.
3. Measure full-dataset retrieval time for both paths.
4. Outside the timed sections, verify that conversion preserves keys, values,
   nested structures, explicit nulls, and omitted optional fields.
5. Produce per-dataset timings, aggregate timings, and explicit failure details.

The starting proof is
[model_retrieval.py](../proof-scripts/model_retrieval.py). Promote its behavior,
not its standalone-script implementation, into the package.

## Agreed behavior and scope

- Exercising models is opt-in. Existing generation calls remain schema-only and
  do not read dataset records or import generated packages.
- Dataset selection is optional. Omission selects all datasets in the selected
  database release; an explicit selection exercises only those datasets.
- Formats remain explicitly selected, as with current model generation.
- Collect exercise failures across datasets and formats, then fail the overall
  operation. Do not stop at the first conversion or verification failure.
- Keep database query behavior and existing generated package layouts unchanged.

### Deferred file-backed work

A more full-featured file-backed dataset store will be designed in a separate
plan. Its API, storage layout, access capabilities, and update semantics are not
decided here. After that work is complete, revisit generating and exercising
models against file-backed datasets.

Do not add a file facade, file-based generation, file CLI commands, or a
multi-backend abstraction in this change. Database-backed exercising does not
depend on the future file-backed store.

## Current implementation

- [generator.py](../../src/pfmsoft/eve_sd/model_generation/generator.py) resolves a
  database release, obtains its schemas, and writes format-specific packages.
- [schema.py](../../src/pfmsoft/eve_sd/model_generation/schema.py) and
  [render.py](../../src/pfmsoft/eve_sd/model_generation/render.py) already operate on
  schema-derived data rather than database records.
- [SdeDatabase](../../src/pfmsoft/eve_sd/database/facade.py) exposes full-dataset
  `get_records()` reads with an optional converter. Results are ordered
  `(key, record)` pairs materialized in memory.
- [the CLI](../../src/pfmsoft/eve_sd/cli/db.py) currently exposes generation as
  `eve-sd db models`. Structured results go to stdout; progress and errors go to
  stderr.
- Generated model and converter modules expose `RELEASE_ID`, `BUILD_NUMBER`,
  and `RELEASE_DATE` constants. The date is an ISO-8601 UTC string ending in `Z`.
  Use these when checking and displaying generated release metadata.

The earlier [generation plan](generate-models.md) describes the initial
database-first implementation. This plan extends it: optional exercising is the
explicit exception to generation never importing generated models.

## Database generation API

Extend the existing database generation method with an optional exercise setting.
Keep schema parsing, rendering, and writing separate from the exercise workflow;
do not refactor generation around hypothetical future storage backends.

```python
result = database.generate_models(
    output=Path("./generated"),
    formats=("dataclass", "msgspec"),
    datasets=None,
    exercise=ModelExerciseOptions(repeats=3),
)
```

The implemented API contract is:

- `exercise=None` preserves existing behavior.
- Database generation keeps its current release selection rules.
- Resolve the database release and selection once. Record release/build,
  datasets, formats, and schema hashes for generation and exercising.
- Never silently switch to a newer current release or a different source.
- Reuse existing schema parsing, shared-model resolution, rendering, formatting,
  overwrite protection, and generated-file reporting.
- Preserve unrelated output files. Preflight exercise-report destinations along
  with generated targets when exercising is requested.

Coordinate database retention with the operation, as with existing queries.
Use the resolved release ID for every exercise read; a change to the current
release must not mix snapshots. If the selected release becomes unavailable,
report the failure rather than falling back to another release.

## Exercise engine

Implement an internal exercise engine using the existing database read API.
Keep verification and reporting separate from database access where useful, but
do not add backend protocols or adapters solely for deferred file support.

### Loading and verification

- Load the packages actually written by this generation operation.
- Check both modules' release metadata constants against the selected database
  release before exercising; report mismatches rather than using stale packages.
- Prefer one isolated worker subprocess per exercise run to avoid changing the
  caller's import path, reusing cached packages from earlier runs, or retaining
  generated types in the application process. Exclude worker startup and
  imports from retrieval timings.
- Open the same existing database in the worker and pass the pinned release,
  dataset/format selection, and schema identities explicitly. Verify those
  identities before exercising; do not resolve the current release again.
- Resolve converters from the selected datasets and formats, not by scanning
  arbitrary module globals.
- Check that converted root objects have the expected representation:
  dictionaries, generated dataclasses, or generated msgspec structs.
- Verify every returned record, not a sample.
- Normalize generated enums and objects recursively. Omit only the appropriate
  missing-field sentinels, never explicit nulls.
- Preserve JSON scalar distinctions; ordinary equality alone must not let
  `True` pass for `1` or hide unintended integer/float changes.
- Compare key types as well as key values. Verify record counts against both the
  raw baseline and indexed dataset counts.

TypedDict conversion is an identity cast, not runtime schema validation.
Dataclass conversion does not generally validate scalar schema constraints.
The report must not describe either as full JSON Schema validation.

### Timing

- Time complete public `get_records()` calls: SQLite reads, JSON decoding, and
  optional conversion, including the normal checks performed by that API.
- Read one raw baseline per dataset/trial, then each selected converter.
- Reuse that baseline across formats and label it as shared in reports.
- Keep one raw dataset plus one converted result at a time; release them outside
  timed sections. Document the API's possible intermediate allocations.
- Keep verification, imports, report writing, and result disposal outside timers.
- Support a positive repeat count, defaulting to one.
- Record every trial and summarize repeats with clearly labeled statistics,
  including median totals. Do not present a sum over three trials as the time
  for one complete pass.
- Record runtime versions, source identity, format order, and cache/GC policy.
  These are exploratory end-to-end measurements, not controlled cold-cache
  benchmarks or conversion-only microbenchmarks.
- Add no performance pass/fail thresholds.

### Collecting failures

- On a conversion or verification failure, record the affected dataset, format,
  trial, stage, and available key/error context. Continue with other
  dataset/format combinations.
- Stop the affected dataset/format at its first error rather than skipping bad
  records and producing a success-shaped partial dataset.
- If a raw baseline cannot load, record the dataset failure and mark dependent
  comparisons blocked. Continue with other datasets.
- An import failure for one format must not prevent exercising other formats.
- Distinguish passed, failed, and blocked/not-completed comparisons. Failed reads
  must not receive successful full-dataset timing/count statistics.
- Catch expected input/conversion failures at these boundaries. Unexpected
  programming errors, interruption, or worker crashes must remain explicit
  operation failures, not ordinary record failures or successful reports.
- Preserve generated files and write an aggregate diagnostic report before
  raising a domain error for a completed run containing failures.
- Make the report and generation result available on that error to API callers.
  Report-writing failures must also be surfaced explicitly.

Generation preflight/render/write failures retain their existing semantics;
collecting exercise failures does not mean trying to exercise packages that
were never successfully generated.

## Results and CLI

- Add typed exercise options, trial results, failures, and aggregate report models.
- Extend `ModelGenerationResult` additively with optional exercise information.
- Persist a versioned JSON exercise report under the generation output root,
  outside the generated Python packages. Write it atomically where practical.
  Keep its overwrite behavior consistent with generated targets.
- Keep generation duration distinct from retrieval durations and verification.
- Reuse the proof script's useful per-dataset and per-format totals. CSV export
  can remain a proof-script convenience initially; do not add an export framework.
- Add `--exercise` and `--exercise-repeat N` to `eve-sd db models`.
- Match existing `--to`, repeated `--format`/`--dataset`, `--overwrite`, and
  `--indent` behavior.
- Reject exercise-only options when exercising is disabled rather than ignoring
  them. Reject nonpositive repeat counts before generation.
- Successful stdout remains structured JSON with report information. Progress
  stays on stderr. Collected exercise failures produce a nonzero exit and an
  actionable diagnostic pointing to the failure report.

## Implementation sequence

1. **Exercise contracts and generation integration**
   - Add typed options, results, failure reports, and the aggregate domain error.
   - Pin database release/schema identities and validate exercise/report options.
   - Preserve schema-only generation and existing overwrite guarantees.
2. **Optional database exercise engine**
   - Add isolated package loading, complete reads, verification, timings,
     failure collection, and typed/persisted reports.
   - Connect it to database generation behind the opt-in option.
3. **CLI and documentation**
   - Add the generation flags to the existing database models command.
   - Update public exports, API/CLI documentation, and the proof-script README.
     Explain memory use, validation limits, timing methodology, retention
     coordination, and failure semantics.
4. **End-to-end acceptance**
   - Run against the existing development database.
   - Confirm that generation and exercise use the same release/schema identities.
   - Verify persisted report contents and default-all/explicit-selection behavior.
   - Keep development data out of automated test dependencies.

The exercise engine depends on the contracts and generation integration; CLI and
end-to-end acceptance follow. No phase depends on the future file-backed store.

## Focused test coverage

Use red/green tests and small offline fixtures; mock external services.

- Database reads: integer/string keys, empty datasets, nested values, and
  converter-enabled full-dataset retrieval.
- Selection: all datasets in the selected release by default; explicit
  selections exclude other datasets; unknown names fail before writing output.
- Generation: existing overwrite behavior, no record reads or generated imports
  by default, pinned release selection, and schema identity verification.
- Exercise: all selected formats, full rather than sampled verification,
  missing-versus-null fields, enums, nested models, representation checks,
  scalar-type changes, and count/key/value mismatches.
- Failure collection: multiple dataset/format failures in one report,
  unaffected comparisons still attempted, blocked baselines, and nonzero CLI
  completion with generated files/report preserved.
- Isolation: two runs using the same generated package names but different
  output directories/releases never reuse the first run's modules.
- Measurement/reporting: excluded verification time, correct repeat aggregation,
  shared baseline accounting, valid report schema, and stdout/stderr separation.

Run the smallest relevant pytest selections, Ruff, and type/syntax checks first.
Escalate to generation/query/CLI regressions for shared code changes. Validate real
performance manually without asserting machine-specific timing thresholds.

## Completion criteria

- Existing database generation remains unchanged unless exercising is requested.
- Database generation can optionally exercise all selected models against the
  same database release and schemas.
- No file-backed store, file-based generation, or file CLI is introduced.
- Reports distinguish functionality failures from successful performance results.
- Every remaining dataset/format is attempted after ordinary exercise failures.
- The operation succeeds only when all required comparisons pass.
- Documentation describes what is and is not validated, timed, or guaranteed.
