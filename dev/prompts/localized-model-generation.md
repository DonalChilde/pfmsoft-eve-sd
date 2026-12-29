# Localized model generation

Status: completed. Implementation added one option beyond this plan:
`--exercise-language`, which sets the exercise language from the CLI.

Follows [localized record retrieval](localized-record-retrieval.md), which is
implemented.

## Goal

Generate an optional second set of models. It must match the records that
`localized=<language>` retrieval returns.

One localized set works for all languages. Only the values differ.

## Decisions

- Default output stays unchanged.
- Localized output uses separate packages: `eve_sde_{format}_localized`.
- The Python option is `localized: bool = False`.
- The CLI flag is `--localized`.
- Retrieval still takes a language. Generation only takes on or off.
- Dataclass converters must reject raw Localized objects.

## Step 0: fix a retrieval gap (completed)

`prepare_localization` did not traverse containers declared as
`"type": ["object", "null"]` or `"type": ["array", "null"]`. Localized values
inside them were returned unchanged, with no error. This is now fixed in
[localization.py](../../src/pfmsoft/eve_sd/localization.py). Other type unions
that contain Localized references raise an error.

## Step 1: schema parsing

Change [schema.py](../../src/pfmsoft/eve_sd/model_generation/schema.py).

- Add a localized mode to `SchemaParser`.
- Treat `$ref: #/$defs/Localized` as a localized string.
- Match the reference, not the model name. The name can be `Localized` or
  `{dataset}_Localized`.
- Do not generate the `Localized` model in localized mode.
- Run `prepare_localization` on each schema first. Generation must reject the
  same schemas that retrieval rejects, such as Localized inside `anyOf`.

## Step 2: type shapes

| Schema position | Localized annotation |
|---|---|
| Required property | `str` |
| Optional property | `str \| None`, plus the format's missing marker |
| Array item or mapping value | `str` |

An optional property can be `None` when it has no requested or English
translation. A required property returns `"NotAvailable"` instead.

## Step 3: rendering and converters

- Write packages to `eve_sde_{format}_localized`.
- Include `str` in the field-name collision check for localized fields.
- msgspec: `str` annotations already reject raw Localized objects.
- Dataclass: add a `localized` converter spec that requires a string.
- TypedDict: the converter remains an unchecked cast.

## Step 4: API and CLI

- Add keyword-only `localized` to `generate_models` in the generator,
  SQLite API, and file store.
- Add `--localized` to `db models` and `store models`.

## Step 5: exercise

- Add a language to `ModelExerciseOptions`. Default to `en`.
- Pass it to the worker.
- Compare localized reads with localized reads that also use the converter.
  Both timings then include localization.
- Load the `_localized` packages.
- Record the language in the report. Increase `schema_version` to 3.
- Write `model-exercise-localized.json`, so it does not collide with the raw
  report.

## Step 6: tests and documentation

Use red/green tests. Cover:

- type shapes in all three formats, including single-dataset selections;
- rejection of raw objects by dataclass and msgspec converters;
- unsupported schemas;
- SQLite and file-store backends;
- the CLI flag;
- localized exercise runs;
- unchanged default output.

Update [models.md](../../docs/models.md), [api.md](../../docs/api.md),
[cli.md](../../docs/cli.md), and [CHANGELOG.md](../../CHANGELOG.md).
