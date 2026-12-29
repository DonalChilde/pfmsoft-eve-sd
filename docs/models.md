# Generate application models

Generate Python models and dataset-specific converters from the schemas stored
for a release. Choose a format based on how your application uses records:

| Format      | Generated models                | Conversion                                                                                                  |
| ----------- | ------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `typeddict` | Typed dictionaries              | A static typing cast; does not validate or copy records                                                     |
| `dataclass` | Frozen dataclasses              | Constructs objects and checks structure and integer enum members; does not generally validate scalar values |
| `msgspec`   | Frozen `msgspec.Struct` objects | Validates values against the generated types during conversion                                              |

For example, generate all three formats from a database:

```bash
eve-sd db models --db ./data/sde.db --to ./generated \
  --format typeddict --format dataclass --format msgspec
```

For a file store, use the same options with `store models`:

```bash
eve-sd store models --store ./data/sde-store --to ./generated \
  --format typeddict --format dataclass --format msgspec
```

Select one or more formats; repeat `--dataset` to select datasets or omit it
for all datasets. Use `--release RELEASE_ID` for a retained historical release.
The JSON result lists generated files. Existing generated files are protected
unless `--overwrite` is supplied. In version 0.6.2 or later and source revisions
containing the overwrite fix, overwriting stages and replaces generated files
individually. Existing regular file permissions are preserved, and replacing a
symbolic or hard link does not modify its target. Generation refuses symbolic
links used as generated package directories; unrelated files are not replaced.
Replacement is not atomic across the whole package: a write failure can leave
earlier files updated.

**Published version 0.6.1 does not contain this fix:** It may write through
symbolic-link directories and, with `--overwrite`, modify symbolic-link or
hard-link targets. Git revisions without the fix may behave the same way. Use a
new, empty output directory with no symbolic links in its path and omit
`--overwrite`. A source checkout may also report version 0.6.1, so that version
number alone does not identify whether the fix is present.

Each format produces an `eve_sde_FORMAT` package with `models.py` and
`converters.py`. Put the output directory on your application's import path
(for example, run `PYTHONPATH=./generated python your_app.py`), then pass a
dataset-named converter to a query:

```python
from pathlib import Path

import msgspec

from eve_sde_msgspec import converters
from pfmsoft.eve_sd import SdeDatabase

with SdeDatabase.open(Path("./data/sde.db")) as db:
    try:
        record = db.get_record("types", 34, converter=converters.types)
    except msgspec.ValidationError as error:
        print(f"Record does not match the generated model: {error}")
        raise
    if record is not None:
        print(record)
```

The converter also works directly on a record dictionary, or with
`store.iter_records("types", converter=converters.types)` for streaming reads.
`msgspec` checks the generated model's types, required fields, and supported
enum values; it is not a full JSON Schema validator. Sync itself does not
perform this conversion or full schema validation. Generated msgspec packages
require `msgspec`; TypedDict and dataclass packages use only the standard
library.

The equivalent Python API is
`db.generate_models(output=Path("./generated"), formats=("msgspec",))`, or the
same call on `store`. Both accept `datasets`, `release`, `overwrite`, and
`exercise`. Generation uses stored schemas, not the contents of records unless
exercising is requested. Coordinate it with retention as with other queries.
The model and converter module docstrings identify the release, build, and format.
Both modules also expose `RELEASE_ID: str`, `BUILD_NUMBER: int`, and
`RELEASE_DATE: str` constants for programmatic checks and display. `RELEASE_DATE`
is the selected release's ISO-8601 UTC timestamp ending in `Z`, preserving any
fractional seconds; it is not the model generation time.

Generation options and result types are grouped in
[`pfmsoft.eve_sd.model_generation`](https://github.com/DonalChilde/pfmsoft-eve-sd/blob/main/src/pfmsoft/eve_sd/model_generation/__init__.py)
and are also available from `pfmsoft.eve_sd`.

Invalid Python names, naming collisions, unsupported schema constructs, and
formatter failures stop generation before files are written. A filesystem
failure during writing can leave some target files changed; the error identifies
the affected paths.

Dataclass and msgspec converters reject unknown model properties, even if a
schema allows them. Regenerate models after schema changes or provide a
different converter. TypedDict converters preserve unknown or missing fields
and enum values; their model docstrings list enum values and any labels.
All formats distinguish omitted fields from explicit null; dataclasses use a
Python 3.15 `sentinel("MISSING")` that serializers must handle, including in
nested objects. Number fields use `int | float`; integer formats `int32` and
`int64` do not enforce ranges.

## Generate localized models

Localized models match records read with a selected language, such as
`db.get_record("types", 34, localized="fr")`. The default models match raw
records. Add `--localized` to the CLI, or `localized=True` to `generate_models`:

```bash
eve-sd db models --db ./data/sde.db --to ./generated \
  --format msgspec --localized
```

Each format produces an `eve_sde_FORMAT_localized` package. It can share an
output directory with the raw package. One localized package works for every
language. Pass its converter with the same `localized` argument:

```python
from pathlib import Path

from eve_sde_msgspec_localized import converters
from pfmsoft.eve_sd import SdeDatabase

with SdeDatabase.open(Path("./data/sde.db")) as db:
    record = db.get_record("types", 34, localized="fr", converter=converters.types)
```

Localized schema positions have these types:

| Position                    | Type                                                        |
| --------------------------- | ----------------------------------------------------------- |
| Required property           | `str`                                                       |
| Optional property           | `str \| None`, and the format can also represent omission   |
| Array item or mapping value | `str`                                                       |

The `dataclass` and `msgspec` converters reject raw Localized objects. The
`typeddict` converter does not check values. Generation rejects schemas that
localized retrieval does not support, such as Localized inside `anyOf`.

## Exercise generated models

Optionally retrieve and check every record after generating models:
The following examples assume a fresh output directory; if you already
generated files at that path, choose another directory. Alternatively, if the
installed version is 0.6.2 or later or the source revision contains the overwrite fix,
check what will be replaced before explicitly passing `--overwrite`.

```bash
eve-sd db models --db ./data/sde.db --to ./generated \
  --format typeddict --format dataclass --format msgspec \
  --exercise --exercise-repeat 3
```

For a file store:

```bash
eve-sd store models --store ./data/sde-store --to ./generated \
  --format typeddict --format dataclass --format msgspec \
  --exercise --exercise-repeat 3
```

`--exercise-repeat` requires `--exercise` and defaults to one trial when omitted.
Omitting `--dataset` selects all datasets in the selected release; otherwise
only selected datasets and formats are exercised. The Python API also supports
file-store sources through `store.generate_models`.

The equivalent Python API is:

```python
from pathlib import Path

from pfmsoft.eve_sd import ModelExerciseError, ModelExerciseOptions, SdeDatabase

with SdeDatabase.open(Path("./data/sde.db")) as db:
    try:
        result = db.generate_models(
            output=Path("./generated"),
            formats=("dataclass", "msgspec", "typeddict"),
            exercise=ModelExerciseOptions(repeats=3),
        )
    except ModelExerciseError as error:
        # Generated packages and the completed diagnostic report are preserved.
        print(error.result.exercise_report_path)
        raise
    print(result.exercise_report_path)
```

The optional typed `result.exercise_report` contains
each dataset/format/trial, failures, schema hashes, release identity, runtime
versions, and timing summaries. Its tagged `source` describes the backend,
path, and storage format version; SQLite reports also include the SQLite runtime
version, while file-store reports include recorded dataset hashes. It is also
saved as `model-exercise.json` in the output root, outside the generated
packages. Existing reports follow `--overwrite` protection, including preflight
refusal before changing generated files. Report writing is atomic.
The report has `schema_version` 3 and a `localized` field, which is `null` for
raw models.

Exercising localized models reads every record with one language. The default
is `en`. Select another with `--exercise-language fr`, which requires
`--exercise` and `--localized`, or with `ModelExerciseOptions(language="fr")`.
Both timed reads include localization. The report records the language and is
saved as `model-exercise-localized.json`.

Without exercising, no worker is started, no records are read, and both exercise
result fields are `None`.

For each dataset and trial, exercising:

1. Times a complete raw read and decodes every JSON record. This baseline is
   shared across formats; do not sum it once per format.
2. Times a separate complete read for each selected format, including JSON
   decoding and its generated converter.
3. Checks counts and each converted root type and recursively normalized value,
   retaining scalar types and missing-versus-null distinctions. SQLite also
   compares the returned record keys against its raw read. These checks happen
   outside the timed reads.

SQLite uses `get_records()` and retains a full raw and converted list for
comparison. The file store consumes JSONL iterators without materializing a
dataset, then rereads and reconverts it in a separate untimed verification pass.
Thus each file-store trial reads the dataset once for the baseline and twice per
format. Both approaches compare every record; neither performs full JSON Schema
validation. TypedDict conversion is an identity cast, not validation. File-store
digest verification is separate and on demand.

Both backends exclude correctness checks from reported read timings, but
they measure different retrieval APIs: SQLite allocates full result lists,
whereas file-store iteration incrementally disposes of objects as it reads.
Use matching dataset versions, schemas, formats, and repeat counts for an
approximate comparison, and account for these differences.

Generation, worker startup, generated imports, and report writing are excluded
from retrieval timings. SQLite result disposal is excluded; streaming
necessarily includes incremental disposal. Summaries are medians of
full-selection totals per trial, not sums across repeats. Reads run in the
reported format order without warmup or cache flushing; GC is collected before
timed reads and remains enabled during them. These are exploratory end-to-end
timings, not controlled cold-cache benchmarks.

Expected conversion/verification failures are collected across datasets and
formats. A failed baseline blocks its comparisons while other datasets continue.
Failed or blocked comparisons do not receive successful full-dataset statistics,
and summaries exclude incomplete trials. Any collected failure raises
`ModelExerciseError`, with `.report` and `.result` available to API callers.
The CLI exits nonzero, leaves stdout empty, and reports the diagnostic path on
stderr. Unexpected worker failures propagate explicitly and may prevent a
completed report from being written.

The worker loads freshly generated packages without changing the caller's
import state and checks their release metadata before using them. It reopens
the selected database or file store with the resolved release ID; end any active
database transaction before requesting exercising. Coordinate retention with
the entire operation. File-store exercising holds only the current record and
converted object during comparison; SQLite reads retain its existing
full-dataset allocation behavior.
