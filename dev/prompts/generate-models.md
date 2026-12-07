# Generate typed models

## Goal

Generate source-code models from upstream dataset JSON Schemas so external
applications can use typed record values without eve-sd shipping or updating
a model for every EVE SDE schema. By default, generate all datasets for a
release into one Python module, reusing equivalent shared schemas.

The database remains schema-tolerant. Eve-sd continues to store complete
records and raw schemas; it does not validate records against the full JSON
Schema and does not import generated model classes. A consuming application
chooses when to regenerate and adopt a model for a specific release.

## Source of truth

Use the raw JSON Schema already stored by eve-sd, selected by release and
dataset. Do not infer public models from database contents or the development
only schema report.

- Python API: `SdeDatabase.get_schema(dataset, release=...)`
- CLI: `eve-sd db schema --dataset ... [--release ...]`
- CLI model generation should select the same release rules as existing database
  queries: current release by default and an explicit retained `--release`.

If a model is generated directly from a downloaded release directory, support
that only as an explicit second input mode. The normal implementation should
use the database as the source so imported and synced schema state is identical
to the records being queried.

## Output formats

Expose three formats from the start:

| Format | Python result | Runtime validation |
| --- | --- | --- |
| `typeddict` | `typing.TypedDict` classes | No; static typing only |
| `dataclass` | frozen `slots=True` dataclasses | No; construction and converters decide whether to validate |
| `msgspec` | frozen `msgspec.Struct` classes | Yes, when decoded or converted with msgspec |

Do not add a frozen-dict format. It would require a third-party immutable
mapping dependency and would not add an Eve-specific benefit. Generated
`TypedDict` output still receives ordinary dictionaries.

The format decision belongs to the application. Eve-sd should not make generated
dataclasses or `msgspec.Struct` types its public runtime record types.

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

These observations describe this local release, not guarantees about future
releases. The downloaded files are development data, not committed test
fixtures; create small representative fixtures for automated tests.

## Package API

Add generation beside the existing public database API rather than changing
existing query return types:

```python
with SdeDatabase.open(db) as database:
    result = database.generate_models(
        output=Path("./models.py"),
        format="dataclass",
        datasets=None,
        release=None,
    )
```

A package-level function may also be provided for a release directory or for
generating one model without opening a database. Keep the database method as
the primary interface.

The result should identify generated files and any unsupported schema
constructs:

```python
@dataclass(frozen=True, slots=True)
class ModelGenerationResult:
    release_id: str
    output: Path
    format: Literal["typeddict", "dataclass", "msgspec"]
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
  [--format typeddict|dataclass|msgspec]
  --output FILE.py
  [--overwrite]
  [--indent INDENT]
```

- Repeat `--dataset` to select multiple datasets; omit it to select all
  datasets in the release.
- Generate the selected datasets together into the single Python file specified
  by `--output`, including when only one dataset is selected.
- Refuse to overwrite the output file unless `--overwrite` is supplied.
- Print a JSON generation report to stdout and schema limitations to stderr.
- Preserve existing CLI error handling and JSON indent behavior.

The CLI should not require an SDE build to be running in order to generate
from an existing database.

## Generated code

Generate one module containing:

- one root record class named `<DatasetName>Record` for each selected dataset;
- nested and list item classes, reusing shared definitions when their schema
  names and fields match;
- an explicit key type or key alias for each dataset's `x-sde-key` field;
- metadata for the format, release, build, and each selected dataset's schema
  hash so generated output is reproducible and identifiable;
- no imports from `pfmsoft.eve_sd` or eve-sd runtime internals.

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
Report the conflicting names and their dataset/schema paths, and check all
names before writing or overwriting the output file.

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
renaming.

## JSON Schema support

Implement support from a small, explicit subset first:

- object properties
- required versus optional properties
- scalar types: boolean, integer, number, string, array, object
- `enum` and string/integer literal values
- array items
- `additionalProperties` with typed values
- `$ref` and local JSON Pointer references
- `anyOf` and `oneOf` unions
- nullable values represented as `null`

Translate unsupported constructs into an explicit warning plus `Any` or
`object`, rather than silently treating them as `object` and losing them.
The first implementation should not claim full JSON Schema compliance.

Special mappings:

- map keys from `integer` content are `dict[int, T]`;
- map keys from `string` content are `dict[str, T]`;
- no type information is invented for arbitrary unknown object values;
- unknown properties are preserved only in `TypedDict` when represented as
  `NotRequired` or by an additional-properties mapping; generated dataclass
  and msgspec types need a documented unknown-field policy.

For `dataclass` and `msgspec` output, decide and test whether unknown fields
are ignored or retained. Eve-sd's existing raw record dictionaries should remain
the canonical full-fidelity representation.

## Typed database access

Keep eve-sd's existing untyped query API stable. Generated types should live
with the consuming application, and eve-sd should not require generated modules
for reads.

The existing `get_record`, `get_records`, and `get_paged_records` methods
accept an optional caller-provided `converter`. Without one they return raw
dictionaries as before; with one they return the converted values, preserving
keys and ordering in list results. Missing records and empty lists do not call
the converter, and conversion exceptions propagate.

For `msgspec` output, an application can pass
`lambda record: msgspec.convert(record, TypesRecord)`. Generated models remain
application-owned; eve-sd does not import them or cast unvalidated dictionaries
to a generated type. A converter returning `None` cannot be distinguished from
a missing single record by the result alone.

## Stability and compatibility

- Generated model classes are application-owned, not eve-sd-owned.
- Generation is deterministic for the selected schemas, format, and naming
  policy, regardless of dataset selection order.
- Include source release ID/build and each dataset's schema hash in the
  generated header.
- Never silently change field types when a schema changes.
- Generation reports removed, added, or weakened fields as schema/warning
  information instead of mutating an existing generated module.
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
- integer and string `additionalProperties`;
- `required` and optional fields;
- enum and union types;
- errors for root and submodel naming collisions, invalid identifiers and
  keywords, without writing or overwriting output;
- dataset-prefixed submodel names, including nested paths;
- selected release and historical schema selection;
- one-dataset, selected-dataset, and all-dataset generation into one file;
- same-named schemas with matching fields shared across datasets, including
  `Localized`;
- differently named schemas with matching fields kept separate;
- similar but non-equivalent schemas kept separate, including differences in
  required fields, nullability, nested types, and additional properties;
- stable shared names and output when dataset input order changes;
- existing-file overwrite refusal;
- unsupported constructs and warnings;
- byte-identical repeated output;
- generated Python syntax and Ruff formatting;
- generated dataclass, TypedDict, and msgspec imports;
- conversion of a real record through each applicable generated format;
- unknown fields and record key mismatch behavior.

Add tests only for behavior introduced here. Mock external HTTP/database
dependencies, and use small fixtures before any full-SDE performance work.

## Implementation sequence

1. Create JSON Schema fixtures and tests. Capture a few representative upstream
   schemas, including nested objects, arrays, maps, optional fields, and one
   local `$ref`.
2. Implement schema parsing and a format-neutral intermediate representation.
   Report unsupported constructs; do not emit an incomplete model silently.
   Identify same-named shared schemas across selected datasets conservatively.
3. Implement naming validation and single-module source rendering for
   `TypedDict`, `dataclass`, and `msgspec.Struct`.
4. Add database/API generation using stored raw schemas and selected releases.
5. Add the `eve-sd db models` CLI command and JSON report output.
6. Document how callers use the existing optional record converters with each
   generated format, including any format-specific validation limitations.
7. Generate and compile a model module against real local database data.
   Manually inspect output before documenting stable naming rules.
8. Add README examples and document schema limitations and schema-change
   responsibility.

## Verification checklist

- [ ] `TypedDict`, dataclass, and msgspec output cover the agreed schema subset.
- [ ] Root record names are unique; dataset-specific submodel names use the
  dataset prefix and remain stable and collision-free.
- [ ] All datasets generate into one file by default; matching same-named
  shared schemas are defined once without merging differently named or
  non-equivalent schemas.
- [ ] Optional and required fields are represented correctly.
- [ ] Integer-keyed and string-keyed maps retain key types.
- [ ] `$ref`, union, enum, array, and unknown-property behavior is explicit.
- [ ] The generated module identifies its release/build and each dataset's
  schema hash.
- [ ] CLI and Python API use the selected release consistently.
- [ ] Existing files are not overwritten without approval.
- [ ] Repeated generation is byte-identical.
- [ ] Generated modules compile and Ruff formats cleanly.
- [ ] Eve-sd core package works without generated modules or third-party
  immutable mapping packages.
- [ ] Existing database reads remain unchanged and pass the full test suite.

