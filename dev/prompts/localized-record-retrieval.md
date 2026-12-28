# Plan: localized record retrieval

## Assumptions

These patterns can be assumed to be true.

The schema for a Localized field is

```json
{
    "Localized": {
      "type": "object",
      "properties": {
        "de": {
          "type": "string"
        },
        "en": {
          "type": "string"
        },
        "es": {
          "type": "string"
        },
        "fr": {
          "type": "string"
        },
        "ja": {
          "type": "string"
        },
        "ko": {
          "type": "string"
        },
        "ru": {
          "type": "string"
        },
        "zh": {
          "type": "string"
        }
      },
      "required": [
        "en"
      ]
    }
  }
```

The language codes represent the currently supported languages. The addition of more languages in the future will require a code update.

Required Localized fields should fall back to the `en` value if the desired
value is missing, and `NotAvailable` if the `en` value is missing. A required
Localized object should never be missing. This is an upstream data expectation,
not a reason to validate required properties during retrieval.


## Status and goal

This is a draft implementation prompt, not an implemented feature. Add an
opt-in `localized` selector to record retrieval from both `SdeDatabase` and
`SdeFileStore`. It selects a language from each localized field and replaces
the localized object in the returned record with the selected string. If that
translation is absent, use `en`. Leave absent localized properties absent; do
not add missing properties or parent objects. If a present optional localized
object has neither the selected translation nor `en`, replace it with `None`
in Python or `null` in JSON. If a required localized value cannot fall back to
`en`, return the literal string `"NotAvailable"` and log the unexpected
condition for developer follow-up.

Expose the selector on the database record-reading CLI commands as well as the
Python APIs. Existing reads without a selector must remain unchanged.

Localized model generation is **not** part of this implementation. See the
suggested follow-up below.

## Current code and constraints

- [Database facade](../../src/pfmsoft/eve_sd/database/facade.py) exposes
  `get_record`, `get_records`, and `get_paged_records`; each accepts an
  optional converter. Multi-record reads return ordered `(key, record)` pairs.
- [Database queries](../../src/pfmsoft/eve_sd/database/queries.py) resolve a
  release, load its dataset schema, and decode stored JSON records.
- [File store](../../src/pfmsoft/eve_sd/file_store/store.py) exposes
  `iter_records`, an incremental iterator with an optional converter. It has
  no indexed lookup or paging API.
- [Database CLI](../../src/pfmsoft/eve_sd/cli/db.py) provides `db get` and
  `db records`. There is currently no file-store record-reading CLI command.
- Both backends expose `get_schema` and retain schemas by release. A schema
  change can accompany reused record content, so the selected release's schema
  matters even when the underlying data is unchanged.
- In the local database's current release `20261217T111834Z`, 54 of 104
  dataset schemas define `Localized`. All 54 definitions are identical
  objects with string properties `de`, `en`, `es`, `fr`, `ja`, `ko`, `ru`,
  and `zh`; only `en` is required and additional properties are disallowed.
  The schemas contain 151 references to `#/$defs/Localized`: 73 occur on
  required properties and 78 on optional properties, including properties in
  nested `$defs`. The local database has only one retained release, so this is
  evidence for that snapshot, not a guarantee about all releases.
- The [generator tests](../../tests/pfmsoft/eve_sd/model_generation/test_generator.py)
  also include a synthetic localized reference inside an array.
- Current generated models represent localized objects, not localized strings.
  Their converters generally will not accept the selected-string shape.

Read [AGENTS.md](../../AGENTS.md), the project overview, and the current source
and tests before implementing. Historical prompts are context, not authority.

## Retrieval contract

Proposed public usage:

```python
record = database.get_record("types", 123, localized="de")
page = database.get_paged_records("types", localized="fr", limit=20)
records = store.iter_records("types", localized="ja")
```

```console
eve-sd db get --dataset types --key 123 --localized de
eve-sd db records --dataset types --localized fr
```

- Add the keyword to all three database read methods and to file-store
  `iter_records`, including their overloads and documentation. Omission
  preserves all current return shapes, conversion behavior, error behavior,
  ordering, filtering, and lazy iteration.
- For a present localized object, select the requested language if available;
  otherwise select `en`. Traverse only values that are present in the record.
  Leave absent localized properties absent, including absent properties in
  existing parent objects. Do not create absent parent objects or properties.
- If a present optional localized field has neither the selected language nor
  `en`, return `None` and log the unexpected condition. If a required
  localized value cannot be selected or fall back to `en`, return the literal
  string `"NotAvailable"` in both Python and JSON and log it. Do not log
  normal absence of an optional property or normal fallback to `en` as an
  error.
- Use the selected release's schema to locate localized values and traverse
  nested objects, arrays, and schema-described mappings. Do not infer
  localization from record keys or validate the record against the schema.
  At a schema-identified `Localized` value, require an object and require the
  translation being used to be a string. A present `null` or other non-object
  value, or a present non-string translation being used, is a conversion
  error; do not treat invalid present values as missing translations. Do not
  validate unused translations or unrelated record fields. Report conversion
  errors using the existing backend-specific integrity errors:
  `ReleaseIntegrityError` for database reads and `FileStoreIntegrityError` for
  file-store reads. Include the selected release, dataset, record key or file
  line when available, and field path.
- Use the project's logging conventions and provide enough context for
  developer follow-up: selected release, dataset, record key or file line when
  available, field path, and requested language. Keep logs out of CLI JSON
  stdout. Do not silently mask other malformed data.
- Define a shared `StrEnum` for the supported language codes, using the
  schema-observed values `de`, `en`, `es`, `fr`, `ja`, `ko`, `ru`, and `zh`.
  Require an exact, case-sensitive match: reject unsupported values rather
  than falling back to `en` for an invalid selector. Accept these exact string
  values as shown in the Python examples and support enum members. Use the
  enum with Typer so CLI help displays the choices; keep API validation and
  CLI choices consistent and document both. Export the enum from the
  package-level public API so callers can pass its members.
- Recognize localized values from the **selected release's schema**, not by
  guessing from keys such as `en` or a property name. Preserve unrelated maps
  and fields, including other objects that happen to contain language-like
  keys. Support the observed `#/$defs/Localized` references, including those
  reachable through nested definitions. Document the supported schema
  patterns; don't build a general-purpose JSON Schema engine.
- Handle localized values in nested objects, arrays, and schema-described
  mappings where applicable. Preserve keys and nonlocalized values. Do not
  mutate the stored data, schemas, or inputs supplied by a caller.
- Apply localization to decoded records **before** any caller-supplied
  converter. Document that existing generated converters expect the original
  shape and generally cannot be combined with this option; custom converters
  must accept the localized shape. Preserve converter exception semantics for
  each backend.
- Pin the file-store iterator's release when iteration first begins, then use
  that release for both schema and data reads. Because the iterator is lazy,
  changes before its first advance may affect which release it selects. Do not
  add locking or mutation detection; document that callers must not update the
  file store while an iterator is in use.
- Prepare schema traversal once per read operation, not once per record.
  Preserve bounded-memory file-store iteration; avoid changing the database
  query's filtering, pagination, or result ordering.
- Do not add a store CLI record-reading command, change storage formats, modify
  persisted records, or introduce general JSON Schema validation.

## Implementation constraints

Do not expand the implementation into general record validation. Prefer
simple, fault-tolerant behavior for the observed upstream patterns over
speculative support for hypothetical schema constructs. Recheck the selected
release's schemas during implementation and explicitly surface incompatible
schema changes rather than silently mislocalizing records. If investigation
reveals other consequential choices, ask before choosing.

## Verification

Use focused, maintained pytest tests with local fixtures for both backends and
the CLI. Include cases that would fail without the feature:

- Selected language, English fallback, English selected, preservation of
  absent optional localized properties and parent objects, and conversion of
  a present optional localized object with no usable translation to `None`.
- Missing translations produce `"NotAvailable"` for required fields and
  `None` for present optional fields, with actionable logs; normal optional
  omission and English fallback are not logged as errors. Check JSON `null`
  and `"NotAvailable"` representations as well as Python values.
- Localized references in nested structures, arrays and mappings, plus an
  unrelated language-shaped object that must not be changed.
- Invalid values at localized conversion sites raise the backend-specific
  integrity errors with actionable context, without validating unrelated
  record fields; exact language-code validation in Python and CLI, enum inputs,
  and CLI help displaying choices.
- Every database retrieval method, file-store streaming and iterator closure,
  and CLI `get`/`records` output and error handling.
- Current and explicitly retained releases with different schemas, including
  reused content. Do not test concurrent store mutation; callers must keep the
  store unchanged while an iterator is in use.
- A custom converter receiving the localized shape, converter error behavior,
  and unchanged unlocalized reads and converters.

Document the selector, fallback, optional-field decisions, output shape,
converter compatibility, errors, examples, and file-store iterator lifetime
and no-update warning in the directly affected API and CLI documentation.
Update the changelog according to the project's workflow. Run focused tests and
relevant lint/format checks without implicitly installing or syncing
dependencies; ask first if a dependency change is needed.

## Suggested follow-up: localized model generation

Design this separately after retrieval. Consider an opt-in generation flag
that produces localized-string field annotations and converters compatible
with records localized by retrieval, while retaining today's generated models
and converters by default. Address optional/null representation consistently
with the final retrieval contract for TypedDict, dataclass, and msgspec
formats. Decide whether generated converters also accept raw localized
objects or only the already-selected shape, how output packages identify their
mode, and how callers avoid mixing incompatible models and data.

Also decide how model exercising selects a language and compares localized
records, and how both backends and CLI model commands expose the mode. These
are suggestions for a later plan, not requirements to implement now.
