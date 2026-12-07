# Proof Scripts

This directoy is a place for proof scripts. scripts, usualy python, that are used to test or prove elements of this project. During the development process scripts may fall out of currency, so should not be automatically considered as current examples of work.

## File-store model generation and exercise

The same workflow is available through `eve-sd store models --exercise`; see
the [application documentation](../../README.md#exercise-generated-models).
The proof script remains useful for creating a unique run directory.

From the repository root, generate all three model formats and exercise every
dataset in the store's current release:

```bash
uv run python dev/proof-scripts/file_store_models.py dev/tmp/sde-store
```

Each run creates a unique directory under `dev/proof-scripts/proof-output/`
containing the generated packages and `model-exercise.json`. The script prints
the report location, trial totals, timing summaries, and any failures; it exits
nonzero when exercising fails. Each trial reads every dataset once for its
baseline and twice per format: once for timed conversion and once for untimed
streaming verification. A full run can take substantial time.

Use `--dataset NAME` (repeatable), `--release RELEASE_ID`, `--repeat N`, or
`--output DIRECTORY` to choose datasets, release, repeat count, or output
parent. A selected output parent must be outside the store.

## Model generation and retrieval

Database-backed model generation now supports the same workflow through
`eve-sd db models --exercise` and the optional `ModelExerciseOptions` Python API.
See the [application documentation](../../README.md#exercise-generated-models).
The standalone script below remains useful for exploratory JSON/CSV comparisons;
unlike the package workflow, it stops at the first verification/conversion error.

Run from the repository root:

```bash
uv run python dev/proof-scripts/model_retrieval.py dev/tmp/sde-db-new/sde.sqlite
```

[model_retrieval.py](model_retrieval.py) generates TypedDict, dataclass, and msgspec
model packages from every dataset schema in the database's current release. For
each dataset it times a complete `SdeDatabase.get_records()` call without a
converter, then a complete call with each generated converter. Every converted
record's key and recursively normalized value are compared with the raw result
outside the timed section, preserving nulls and omitting missing optional fields.
Counts are checked against dataset metadata. Errors stop the script with a
nonzero exit status; a successful report means every record passed.

Options:

- The database path is required.
- `--release RELEASE_ID` selects a retained release instead of the current one.
- `--repeat N` repeats all reads and checks (default: 1).
- `--output DIRECTORY` changes the output parent.

Each invocation creates a unique run directory under
[proof-output/](proof-output/) by default, containing `generated/`, `timings.json`,
and `timings.csv`. Console output shows each dataset/format timing and aggregate
totals. JSON also includes generation time, release and runtime metadata, and the
measurement method. Generation/import time and verification are excluded from
retrieval timings.

The same raw baseline is shown for all three formats within a dataset/trial;
do not sum it across formats. TypedDict conversion is a runtime identity cast,
not object construction or validation. Timings include SQLite retrieval and JSON
decoding, not just conversion. Reads run in a fixed order (raw, TypedDict,
dataclass, msgspec), without cache flushing or warmup, so these are exploratory
measurements, not controlled cold-cache benchmarks.

Full results are materialized, not paged: memory must accommodate a raw dataset
plus one converted dataset (and the retrieval API's intermediate allocations).
Only one dataset/format pair is retained at a time. Nothing is imported into or
changed in the input database.