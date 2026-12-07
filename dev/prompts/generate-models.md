# Generate typed models

## Goal

Generate source-code models from upstream dataset JSON Schemas so external
applications can use typed record values without eve-sd shipping or updating
a model for every EVE SDE schema. By default, generate all datasets for a
release into one models module per selected format, reusing equivalent shared
schemas. Each format has a separate package with its own converter module.

The database remains schema-tolerant. Eve-sd continues to store complete
records and raw schemas; it does not validate records against the full JSON
Schema and does not import generated model classes. A consuming application
chooses when to regenerate and adopt a model for a specific release.

## Source of truth

Use the raw JSON Schema already stored by eve-sd, selected by release and
dataset. Do not infer public models from database contents or the development
only schema report.

- Python API: `SdeDatabase.get_schema(dataset, release=...)`
- `SdeDatabase.list_datasets(release=...)` provides each stored schema hash.
- CLI: `eve-sd db schema --dataset ... [--release ...]`
- CLI model generation should select the same release rules as existing database
  queries: current release by default and an explicit retained `--release`.

Resolve the release once at the start of generation and use that release ID for
the dataset list, schemas, and metadata, so a change to the current release
cannot mix snapshots. Use the stored schema hashes from the selected release;
do not recompute them from re-serialized schema dictionaries, which may have
different bytes. As with other database queries, callers must coordinate
generation with retention.

If a model is generated directly from a downloaded release directory, support
that only as an explicit second input mode. The normal implementation should
use the database as the source so imported and synced schema state is identical
to the records being queried.

## Output formats

Expose three formats from the start:

| Format | Python result | Runtime validation |
| --- | --- | --- |
| `typeddict` | `typing.TypedDict` classes and converters | Converters construct nested values and enum members; they do not generally validate scalar types |
| `dataclass` | frozen `slots=True` dataclasses and converters | Converters construct nested values and enum members; they do not generally validate scalar types |
| `msgspec` | frozen `msgspec.Struct` classes | Yes, when decoded or converted with msgspec |

Do not add a frozen-dict format. It would require a third-party immutable
mapping dependency and would not add an Eve-specific benefit. Generated
`TypedDict` output still receives ordinary dictionaries.

The format decision belongs to the application. Eve-sd should not make generated
dataclasses or `msgspec.Struct` types its public runtime record types. The
caller must explicitly select one or more output formats in both the API and
CLI; there is no default format. All three formats can be selected in one
generation command.

## Local schema naming check

The locally downloaded release `20261202T110648Z` contains 104 schema files.
A read-only check found no invalid Python identifiers or keywords among dataset
names, declared property names, and `$defs` names. A provisional root-name
conversion that removes leading underscores and uppercases the first remaining
character produced no collisions. This is not a test of the final generator's
naming algorithm or of all generated nested paths.

`$defs/Localized` appears in 54 datasets with identical JSON definitions; only
`en` is required. `Issuer` appears identically in two schemas. By contrast,
`Activity`, `Annotations`, `Matcher`, and `Parameter` each have different
definitions in two datasets. Use these as examples for shared versus
dataset-specific names. Exact JSON equality alone is not sufficient for
definitions containing references: compare referenced schemas in their original
contexts as well.

For a preliminary name-collision check, root names were formed by removing
leading underscores from the dataset name, uppercasing its first remaining
character, and appending `Record`. Repeated, identical definitions without
references used their shared name; other `$defs` used
`<dataset>_<definition>`. The resulting 227 distinct root and definition
names had no collisions or invalid identifiers in this release. For example,
the two different `Activity` definitions became `blueprints_Activity` and
`industryModifierSources_Activity`.

No inline object schemas with explicit `properties` were found, so this check
does not validate naming nested inline objects or arrays in future schemas.
It also does not exercise source rendering, Python imports, or the final
reference-aware equivalence algorithm. Repeat the check with the actual
generator before treating its naming rules as validated.

For release `20261201T110701Z`, all 104 dataset names are valid converter
function identifiers and none matches the common imports checked (`models`,
`msgspec`, `typing`, and related generated type names). The four proposed
dataset-and-path-prefixed enum names are unique, and their declared names and
values can construct `IntEnum` classes. This is a preliminary check, not a
proof that every generated name or import is collision-free.

These observations describe this local release, not guarantees about future
releases. The downloaded files are development data, not committed test
fixtures; create small representative fixtures for automated tests.

## Local schema construct check

The same 104 schemas declare objects, arrays, strings, integers, numbers and
booleans, with 301 local references, 120 array item declarations and 10
enums. All 281 object schemas declare `additionalProperties: false`. Integer
and number fields use `int32`, `int64`, and `double` format annotations.
No `anyOf`, `oneOf`, nullable types, or typed `additionalProperties` mappings
were observed in this release; their future support still needs fixtures.

All 301 references are local JSON Pointers without sibling keywords. They
resolve within their respective schema documents, and the reference graph has
no detected cycles in this release. The 10 enum declarations contain integer
or string values. A msgspec experiment confirmed `Literal` conversion for
integer and string values, rejection of values outside the enum, JSON decoding of
an integer literal field, and a simple recursive struct reference.

A separate experiment found that msgspec rejects a union of multiple untagged
structs with `TypeError`. Do not assume arbitrary `anyOf` or `oneOf` object
unions can be decoded as msgspec structs, and do not invent discriminator tags
that are absent from upstream records. Report unsupported representations
explicitly and test them with synthetic schemas.

The `dogmaAttributes.defaultValue` field is declared `number` with format
`double`, but local records contain both JSON integers and floating-point
values. In a msgspec experiment, converting an integer to `float` produced a
float, while converting to `int | float` preserved the original numeric type.
Generate `int | float` for JSON Schema `number` to retain that distinction.
Generate `int` for integer fields; treat `int32` and `int64` as annotations
and document them without enforcing a range. Likewise, do not normalize a
`double` value to `float` merely because of its format annotation.

Four integer enums have `x-enum-varnames`, a list of labels corresponding to
the enum values. Generate named integer enums for these labeled values; use
`Literal` for supported enum declarations without labels.
For release `20261201T110701Z`, a root-level check of all 3,499
`dogmaEffects` records found no unknown properties, missing required
properties, or root enum values outside their declarations. This did not check
nested values or full JSON Schema validity.

An optional property is not necessarily nullable. For example, `Localized`
requires `en` but its other language properties may be absent and are declared
as strings, not null. A msgspec experiment confirmed that a `str | None`
field defaulting to `None` accepts both omission and explicit null, whereas a
`str | msgspec.UnsetType` field defaulting to `msgspec.UNSET` distinguishes
omission and rejects null.

## Package API

Add generation beside the existing public database API rather than changing
existing query return types:

```python
with SdeDatabase.open(db) as database:
    result = database.generate_models(
        output=Path("./generated"),
        formats=("dataclass", "msgspec", "typeddict"),
        datasets=None,
        release=None,
        overwrite=False,
    )
```

A package-level function may also be provided for a release directory or for
generating one model without opening a database. Keep the database method as
the primary interface.

The result should identify generated files and any non-fatal notices:

```python
@dataclass(frozen=True, slots=True)
class ModelGenerationResult:
    release_id: str
    output: Path
    formats: tuple[Literal["typeddict", "dataclass", "msgspec"], ...]
    files: tuple[Path, ...]
    warnings: tuple[str, ...]
```

Do not expose this dataclass unless it is useful to the public CLI/API surface.
CLI JSON output may use an equivalent plain mapping.

## CLI

Add a database subcommand:

```text
eve-sd db models
  --db PATH
  [--release RELEASE_ID]
  [--dataset DATASET]
  --format typeddict|dataclass|msgspec [...]
  --output DIRECTORY
  [--overwrite]
  [--indent INDENT]
```

- Repeat `--dataset` to select multiple datasets; omit it to select all
  datasets in the release.
- Require at least one `--format`; repeat it to generate multiple formats in
  one command. Reject missing or unsupported values.
- Generate all selected datasets in one `models.py` per selected format,
  including when only one dataset is selected.
- Write format-specific packages under the output directory:

  ```text
  generated/
    eve_sde_typeddict/
      __init__.py
      models.py
      converters.py
    eve_sde_dataclass/
      __init__.py
      models.py
      converters.py
    eve_sde_msgspec/
      __init__.py
      models.py
      converters.py
  ```

- Refuse to overwrite any generated target file unless `--overwrite` is
  supplied. Overwrite applies only to the generated target files; preserve
  unrelated files in existing output directories.
- Reject unknown dataset names before writing output. Report generated paths
  for every selected format so callers know which packages to copy.
- Print a JSON generation report to stdout. Report errors on stderr with a
  nonzero exit status, following existing CLI conventions.
- Preserve existing CLI error handling and JSON indent behavior.

For example:

```bash
eve-sd db models --db ./data/sde.db --output ./generated \
  --format typeddict --format dataclass --format msgspec
```

The CLI should not require an SDE build to be running in order to generate
from an existing database.

## Generated code

For each selected format, generate a package with a `models.py` containing:

- one root record class named `<DatasetName>Record` for each selected dataset;
- nested and list item classes, reusing shared definitions when their schema
  names and fields match;
- an explicit key type or key alias for each dataset's `x-sde-key` field;
- metadata for the format, release, build, and each selected dataset's schema
  hash so generated output is reproducible and identifiable;
- no imports from `pfmsoft.eve_sd` or eve-sd runtime internals.

Generate a sibling `converters.py` using package-relative model imports, with
one function named exactly after each dataset. For example, callers can import
`converters` from `eve_sde_msgspec` and use `converters.dogmaEffects`.
Generate an `__init__.py` so each output is an importable package that can be
copied into a consuming project. The selected format determines the package's
model and converter behavior.

An in-memory prototype using a simple `agentTypes` record confirmed that
package-relative model imports, dataset-named converter functions, and runtime
return annotations work for all three formats. It also rejected an unknown
field in each format. A separate Pylance probe in a workspace test file found no
`assert_type` mismatches for representative TypedDict, dataclass, and msgspec
converters passed to database query methods; an intentional incorrect
assertion produced the expected diagnostic. The probe was removed afterward.
These were not generated packages and did not exercise nested conversion or all
schemas. Verify those separately using the actual generated packages.

Emit Python source already formatted according to this project's Ruff
configuration. Running `ruff format` on a generated file must make no changes;
the generator must not require consumers to run a formatter afterward. Ruff is
an approved runtime dependency and is run during generation with a fixed
configuration; formatter failures abort before any output is written.

Identify shared definitions across all selected schemas, not only within one
dataset. Reuse a model only when its schema name and all its fields match.
For example, the upstream `$defs/Localized` definitions in the `ancestries`
and `categories` schemas can share one `Localized` class.

A matching field includes its required status, nullability, type and nested
structure. Object-level additional-properties behavior and other represented
constraints must also agree. Resolve references in their originating schema
before comparing them. Do not merge differently named definitions even if their
fields match, or same-named definitions whose fields or constraints differ.
When equivalence is uncertain, keep separate definitions rather than weakening
a type.

Use the shared schema name, such as `Localized`, when it is a valid, unambiguous
Python class name. Name dataset-specific submodels `<dataset>_<submodel-name>`;
include the nested path when needed to distinguish submodels in the same
dataset. Different same-named definitions use dataset-specific names rather
than a shared name. Sort datasets and definitions independently of input
traversal order. Preserve separate root record classes for each dataset even
when their schemas are equivalent.

Top-level `<DatasetName>Record` names must be unique. If dataset names
normalize to the same record name, fail generation. Likewise, fail on any
remaining naming collision or invalid Python identifier, including keywords;
do not add suffixes or silently rename fields to make generation succeed.
Converter function names must also be valid, unique identifiers. Report the
conflicting names and their dataset/schema paths, and check all names before
writing or overwriting output files. Check names against imports and generated
helpers in the relevant module as well; do not allow a converter or model to
shadow a name it needs at runtime.

Use upstream field names verbatim as Python attribute or key names. Do not
silently translate `camelCase`, snake_case, or `typeID`. A dataset name can be
converted to a PascalCase class prefix, but field names must remain exact.
Document and test the naming and error rules.

Generated `dataclass` definitions should use keyword-only construction:

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class TypesRecord:
    typeID: int
```

`TypedDict` output should use `Required` and `NotRequired` instead of
emitting every property as required with a default of `None`.

`msgspec.Struct` output should retain upstream field names without automatic
renaming. Set `forbid_unknown_fields=True` on every generated struct so
conversion or decoding raises a `msgspec.ValidationError` for unknown model
properties, including in nested structs. This is intentionally strict even
when a schema permits additional properties; report any resulting
representation limitation rather than claiming unknown fields are preserved.
Typed mapping entries are not unknown struct properties.

### Missing and nullable fields

Preserve the distinction between an absent field and an explicit null in all
output formats. Requiredness and nullability are independent:

| Property | Generated representation |
| --- | --- |
| Required, non-nullable | Required value of its declared type |
| Required, nullable | Required value of its declared type or `None` |
| Optional, non-nullable | Declared type or a missing-value sentinel |
| Optional, nullable | Declared type, `None`, or a missing-value sentinel |

Treat each output format independently:

- `TypedDict` expresses missing fields with `NotRequired`; null is included in
  the value type only when the schema permits it.
- msgspec structs use `msgspec.UNSET` and `msgspec.UnsetType`.
- Dataclasses use a distinct sentinel defined in the generated module, with
  standard-library imports only. Do not default an absent non-nullable field
  to `None`.

Verify how each format's conversion and serialization handle missing and null.
Dataclass construction alone does not validate field types; explicitly document
that applications need a serializer that understands the dataclass sentinel,
including for nested records, instead of claiming faithful serialization
round trips.

### Dataclass converters

Generate a converter in `converters.py` for each dataset's root dataclass. It
accepts a decoded record dictionary and constructs the root and its nested
dataclasses, including model values in arrays and mappings. The converter is
suitable for passing to the existing database `converter` argument.

- Use only the standard library in generated dataclass modules.
- Omitted optional fields retain the missing sentinel; explicit `None` is
  passed through rather than replaced by the sentinel.
- Reject unknown record properties with a clear error identifying their
  location, including properties of nested model objects. Map entries
  permitted by a supported mapping schema are not unknown model properties.
- Do not perform general type or JSON Schema validation. A converter may
  fail when a value cannot be traversed to construct the required nested
  model, or a required constructor argument is missing. Construct labeled
  enum members from their integer values; unknown enum values raise `ValueError`.
  Otherwise, explicit `None` for a non-nullable scalar is not rejected by type
  validation.
- If needed for static typing, use narrow `typing.cast` expressions for
  unvalidated scalar values; they state an assumption and do not validate it.
- If a supported schema construct cannot be converted unambiguously, report
  the limitation explicitly rather than returning an incorrectly shaped
  model.
- Document that converter failures propagate through database queries and
  that adding upstream properties requires regenerating the model or choosing
  a different caller-provided converter.

#### Conversion experiment

With the project's installed msgspec, a `TypedDict` using `NotRequired` and a
`msgspec.Struct` using `UNSET` both converted representative dictionaries and
encoded absent fields without emitting them. An explicit nullable null was
preserved, and null for a non-nullable field raised `msgspec.ValidationError`.

A dataclass using a custom sentinel type preserved omission on direct
construction, but `msgspec.convert` rejected unions containing that custom
type. A dataclass using `msgspec.UNSET` and `msgspec.UnsetType` passed the same
conversion and JSON encoding checks as the struct. This introduces a msgspec
dependency into generated dataclass modules, so it is not used for the
standard-library dataclass output. A separate direct-construction check
confirmed that passing a nested dictionary to a dataclass leaves it as a
dictionary rather than constructing the annotated nested dataclass. Plain
dataclass construction does not validate nulls.

The local `agentTypes` schema is a useful simple fixture: both its fields are
required, so additional synthetic or real schemas are needed to test omission
and null independently.

### Named enums

When an integer enum supplies `x-enum-varnames`, generate a standard-library
`IntEnum` with the declared names and corresponding values, and type the model
field as that enum. Preserve the upstream names; reject invalid or duplicate
names, collisions, and mismatched name/value counts with a clear error rather
than silently renaming or dropping entries. An enum without names uses
`Literal` values instead.

Name each enum using the dataset prefix and schema path, for example
`dogmaEffects_Distribution` or
`dogmaEffects_DogmaEffectsModifierInfo_Operation`. Apply the same naming
validation and collision errors as for other generated model names.

The generated dataclass converter constructs enum members from record values.
msgspec conversion also returns enum members and rejects unknown values. A
`TypedDict` declaration does not itself convert the integer stored in the
database: consumers must use the generated converter before treating those
fields as enum instances.

### TypedDict converters

Generate a converter in `converters.py` for each dataset's root `TypedDict`. It
accepts a decoded record dictionary and constructs a new typed dictionary,
including nested dictionaries, lists, mappings, and labeled enum members. Its
return annotation is the dataset's root `TypedDict`, so it can be passed
directly to the database query methods.

- Use only standard-library imports in generated TypedDict modules.
- Keep absent optional keys absent; preserve explicit `None` values.
- Reject unknown properties at root and nested typed objects with a clear
  location, while accepting entries in supported mapping schemas. Reject
  missing required keys rather than returning an incomplete typed shape.
- Construct labeled enum members; unknown enum values raise `ValueError`.
  Otherwise do not perform general scalar or JSON Schema validation. A value
  that cannot be traversed to construct a nested shape may still fail.
- Where a type checker needs help for unvalidated scalar values, narrowly
  scoped `typing.cast` may express the schema assumption; it does not validate
  the value. Do not cast an entire raw record to the generated `TypedDict`.
- Document that converter failures propagate through database queries and
  that adding upstream properties requires regenerating the model or choosing
  a different caller-provided converter.

The project's installed `msgspec.convert` can convert a `TypedDict` and its
enum values, but silently drops unknown root and nested keys. The generated
converter must not rely on that behavior for unknown-field handling.

With postponed annotations, a prototype `TypedDict` exposed an optional
`NotRequired` key in its runtime `__required_keys__`. Do not infer the
converter's required and optional keys solely from that attribute; use the
source schema's declarations. The experiment is specific to the installed
Python version, so test actual generated output on supported interpreters.

## JSON Schema support

Implement support from a small, explicit subset first:

- object properties
- required versus optional properties
- scalar types: boolean, integer, number, string, array, object
- `enum` and string/integer literal values
- array items
- `additionalProperties` with typed values
- `$ref` and local JSON Pointer references
- `anyOf` and `oneOf` unions only where the selected format can represent
  their semantics and perform any required conversion correctly
- nullable values represented as `null`

If a construct cannot be represented correctly in the selected format, fail
generation with the dataset, schema path, construct, and reason. Do not emit
an `Any` or `object` fallback for an unsupported construct. Explicitly
unconstrained schema values may use a documented broad type; they are not
unsupported fallbacks. The first implementation should not claim full JSON
Schema compliance.

Validate all selected schemas, names, and output paths, and render all files,
before writing any generated files. Treat publication as ordinary file
operations: refuse existing target files without `--overwrite`, and preserve
unrelated files. Report generation and filesystem errors explicitly. Multiple
files cannot be updated atomically as a group; if a write fails after earlier
files were written, report the failure, which paths were already changed, and
whether the failing path may be incomplete.

Special mappings:

- JSON object keys are strings; do not generate integer map keys merely because
  their text looks numeric;
- preserve integer and floating-point values for `number`; document `int32`,
  `int64`, and `double` formats without enforcing integer ranges or coercing
  numeric values;
- no type information is invented for arbitrary unknown object values;
- `TypedDict` values are ordinary dictionaries at runtime, but `NotRequired`
  only marks declared keys as optional; it does not type arbitrary extra keys.
  Establish explicit support or a reported limitation for schemas mixing
  declared properties and typed additional properties.

TypedDict and dataclass converters, and msgspec structs, reject unknown model
properties. Eve-sd's existing raw record dictionaries remain the canonical
full-fidelity representation.

## Typed database access

Keep eve-sd's existing untyped query API stable. Generated types should live
with the consuming application, and eve-sd should not require generated modules
for reads.

The existing `get_record`, `get_records`, and `get_paged_records` methods
accept an optional caller-provided `converter`. Without one they return raw
dictionaries as before; with one they return the converted values, preserving
keys and ordering in list results. Missing records and empty lists do not call
the converter, and conversion exceptions propagate.

For `msgspec` output, the generated dataset converter uses `msgspec.convert`
with the corresponding struct and propagates validation errors. Generated
models remain application-owned; eve-sd does not import them or cast
unvalidated dictionaries to a generated type. A converter returning `None`
cannot be distinguished from a missing single record by the result alone.

```python
from eve_sde_msgspec import converters

record = db.get_record("dogmaEffects", 1, converter=converters.dogmaEffects)
```

For dataclass output, pass the generated dataset converter directly. Its job is
construction, not full validation; it rejects unknown model fields and retains
the missing sentinel as described above.

For TypedDict output, pass the generated dataset converter directly to construct
the declared dictionary shape and enum members. Like the dataclass converter,
it is not a general validator. If source scalar values do not match their
schema, the returned value may not satisfy its static annotation; database
import does not perform full schema validation.

## Stability and compatibility

- Generated model classes are application-owned, not eve-sd-owned.
- Generation is deterministic for the selected schemas, format, and naming
  policy, regardless of dataset selection order.
- Include source release ID/build and each dataset's schema hash in the
  generated header.
- Do not silently weaken unsupported types; report an error instead. Generated
  output identifies source schema hashes so applications can review changes
  between versions.
- Eve-sd is responsible for preserving raw records and schemas across
  schema-only changes. The consuming application is responsible for deciding
  whether to regenerate and migrate.
- Re-running generation in a clean directory with the same inputs must produce
  byte-identical source files.

## Testing

Use red/green tests for:

- every supported JSON Schema construct;
- nested objects and arrays;
- local `$ref` chains and cycles;
- local reference resolution scoped to each dataset, missing references, and
  msgspec's limitation on multiple untagged struct alternatives;
- typed `additionalProperties`, including numeric-looking JSON object keys;
- required and optional fields, independently of nullability, including
  missing versus explicit null in each applicable format;
- enum and union types;
- labeled integer enums, including generated names, matching values, invalid
  labels, and conversion of known and unknown values in each applicable format;
- preservation of integer and floating-point values for `number`, including
  fields annotated with the `double` format;
- errors for root and submodel naming collisions, invalid identifiers and
  keywords, without writing or overwriting output;
- dataset-prefixed submodel names, including nested paths;
- selected release and historical schema selection;
- resolving the current release once, including a change to current during
  generation, with schema hashes taken from that selected release;
- an explicit format is required by both the API and CLI;
- one-dataset, selected-dataset, and all-dataset generation into one models
  module per format, with converters in a separate module;
- one command generating all three packages, with dataset-named converter
  imports from each package;
- generated names colliding with imports or helpers, and imports of each copied
  package without eve-sd installed;
- same-named schemas with matching fields shared across datasets, including
  `Localized`;
- differently named schemas with matching fields kept separate;
- similar but non-equivalent schemas kept separate, including differences in
  required fields, nullability, nested types, and additional properties;
- stable shared names and output when dataset input order changes;
- unknown dataset refusal and existing-file overwrite refusal before writing;
- overwrite changes only generated target files and preserves unrelated files;
- unsupported constructs produce actionable errors before writing output,
  including with overwrite enabled;
- write failures report already changed paths and preserve unrelated files;
- byte-identical repeated output;
- generated Python syntax and an unchanged result from
  `uv run ruff format --check` for each output format;
- generated dataclass, TypedDict, and msgspec imports;
- conversion of a real record through each applicable generated format;
- dataclass conversion of nested objects, arrays and mappings, missing fields,
  explicit nulls, unknown fields, and conversion through database queries;
- TypedDict conversion of nested objects, arrays and mappings, absent and
  required keys, explicit nulls, enum values, unknown keys, and conversion
  through database queries with the inferred return type;
- static type-checking of actual generated converter return types and their
  use with database query methods for all three formats;
- TypedDict optional keys with postponed annotations, without relying solely
  on runtime `__required_keys__`;
- msgspec conversion and JSON decoding reject unknown root and nested
  properties while accepting supported mapping entries;
- unknown fields and record key mismatch behavior.

Add tests only for behavior introduced here. Mock external HTTP/database
dependencies, and use small fixtures before any full-SDE performance work.

## Implementation sequence

1. Create JSON Schema fixtures and tests. Capture a few representative upstream
   schemas, including nested objects, arrays, maps, optional fields, and one
   local `$ref`.
2. Implement schema parsing and a format-neutral intermediate representation.
   Reject unsupported constructs; do not emit an incomplete model.
   Identify same-named shared schemas across selected datasets conservatively.
3. Implement naming validation and package rendering for `TypedDict`,
   `dataclass`, and `msgspec.Struct`, including dataset-named converters.
4. Add database/API generation using stored raw schemas and selected releases.
5. Add the `eve-sd db models` CLI command and JSON report output.
6. Document how callers use the existing optional record converters with each
   generated format, including any format-specific validation limitations.
7. Generate and compile a model module against real local database data.
   Exercise all three formats and representative records, and manually inspect
   output before documenting stable naming rules.
8. Add README examples and document schema limitations and schema-change
   responsibility.

## Verification checklist

- [ ] `TypedDict`, dataclass, and msgspec output cover the agreed schema subset.
- [ ] Root record names are unique; dataset-specific submodel names use the
  dataset prefix and remain stable and collision-free.
- [ ] All datasets generate into one models module per selected format;
  matching same-named shared schemas are defined once without merging
  differently named or non-equivalent schemas.
- [ ] Each selected format has its own importable package and dataset-named
  converter module; all formats can be generated with one command.
- [ ] Optionality and nullability remain distinct, including on conversion and
  serialization where supported.
- [ ] Generated dataclass converters construct nested records and enum members,
  preserve missing fields, and reject unknown properties without promising
  general type validation.
- [ ] Generated TypedDict converters construct nested dictionaries and enum
  members, preserve missing keys, and reject unknown or missing required keys.
- [ ] Generated msgspec structs reject unknown root and nested properties.
- [ ] JSON object keys remain strings, including numeric-looking keys.
- [ ] `$ref`, union, enum, array, and unknown-property behavior is explicit.
- [ ] The generated module identifies its release/build and each dataset's
  schema hash.
- [ ] CLI and Python API use the selected release consistently.
- [ ] Both interfaces require an explicit supported output format.
- [ ] Existing files are not overwritten without approval.
- [ ] Repeated generation is byte-identical.
- [ ] Generated modules compile and `uv run ruff format --check` passes without
  modifying them for every output format.
- [ ] Eve-sd core package works without generated modules or third-party
  immutable mapping packages.
- [ ] Existing database reads remain unchanged and pass the full test suite.

