# Plan: migrate serialization and validation to msgspec

## Goals and scope

- Replace Pydantic usage for metadata and reports with msgspec. Keep
  `pydantic-settings` for configuration loading; evaluating its replacement
  and removing Pydantic entirely are separate work. Retain `pydantic` as a
  direct dependency if needed by the remaining configuration code.
- Replace project-owned direct PyYAML calls and YAML I/O through
  `pfmsoft.eve_snippets.yaml_io` with msgspec where behavior can be preserved.
  This does not require changing `pfmsoft-eve-snippets` itself.
- If MessagePack proves suitable, remove pickle as a supported database
  record format, accepting the resulting breaking change. Do not assume that
  MessagePack preserves every Python or YAML type automatically.
- Preserve the public CLI and API behavior except for explicitly approved
  format and compatibility changes. Keep this document a plan; implementation,
  dependency changes, and generated files are separate work.

## Current inventory

| Area | Current behavior | Migration targets |
| --- | --- | --- |
| Metadata | msgspec validates extracted directory/ZIP metadata. | [`sde_metadata.py`](../../src/pfmsoft/eve_sd/helpers/sde_metadata.py); both source variants and ZIP paths. |
| Reports | msgspec validates/serializes nested dataclasses as JSON strings, including optional indentation. | [`performance/models.py`](../../src/pfmsoft/eve_sd/performance/models.py), [`schema_inspection/models.py`](../../src/pfmsoft/eve_sd/schema_inspection/models.py), and report CLI consumers. |
| Settings | `pydantic-settings` loads the application directory, environment, `.env`, and `.env.dev`; `get_settings` normalizes paths and creates directories. | Keep [`settings.py`](../../src/pfmsoft/eve_sd/settings.py) and its configuration behavior unchanged. |
| YAML I/O | Application YAML input and output use msgspec. Output warns on stderr when binary values, sets or tuples change type. | Browse and development fixture output; standalone scripts are separate. |
| JSON/JSONL | `eve_snippets.json_io` handles raw JSON and JSONL, exports, and some reports. | Migrate only where useful and compatible; preserve line-by-line JSONL processing and existing contracts. |
| SQLite records | [`db/models.py`](../../src/pfmsoft/eve_sd/db/models.py) supports JSON and MessagePack for int- and str-keyed records. `DatabaseSettings` records one format for the database. | [`db/load_datasets.py`](../../src/pfmsoft/eve_sd/db/load_datasets.py), [`db/helpers.py`](../../src/pfmsoft/eve_sd/db/helpers.py), [`db/query.py`](../../src/pfmsoft/eve_sd/db/query.py), and DB create/browse commands. |
| Defaults | DB creation defaults to JSON for JSONL and MessagePack for YAML. | [`cli/db/create.py`](../../src/pfmsoft/eve_sd/cli/db/create.py), CLI help and [`README.md`](../../README.md). |
| Scripts | `scripts/dev/generate_yaml_test_data.py` and `scripts/dev/yaml_json_roundtrip.py` use PyYAML; the latter also uses Pydantic and references old model imports. | Assess these standalone scripts separately; preserve YAML output semantics. |

Re-run searches for imports, wrappers, format names and format-dispatch branches
before implementation; this inventory is a starting point, not an exhaustive
public API assessment.

## Compatibility spike (Python 3.15.2, msgspec 0.22.0)

- All 60 bundled YAML fixtures decoded with the existing loader and msgspec to
  matching values and types. Their 176 records and the 167 bundled JSONL
  records round-tripped through MessagePack with matching nested values and
  types.
- All 675,873 records in the locally available YAML build 3466501 (102 files)
  round-tripped through MessagePack with matching nested values and types.
  This checked msgspec-decoded records, not end-to-end SQLite behavior.
- All 679,095 records in local JSONL build 3772124 (102 files) decoded to
  matching values and types with the existing parser and msgspec. Each record
  also round-tripped through msgspec JSON and MessagePack, including exact
  floating-point bits. This is a different build from the YAML data; no
  cross-build comparison was performed.
- In-memory SQLite write/query checks covered the YAML build in two runs
  (86 mapping-record files, then 16 remaining files after adding list-record
  support), and all 102 JSONL files with MessagePack. The second JSONL run
  read 679,095 records; the remaining YAML files contained 98,089 records.
  CLI-created on-disk databases were also tested with small fixtures. These
  checks do not establish compatibility with every future SDE value or type.
- Raw YAML dataset loading, its DB creation/schema/compare callers, and ZIP
  metadata decoding now use msgspec. YAML export and development fixture
  loading share the same decoder.
- msgspec 0.22.0 YAML encoding changes `bytes` to base64 strings and sets to
  lists, unlike the existing safe YAML encoder. Application YAML output warns
  on stderr before converting these and other supported lossy container types.
  Database records now support JSON or MessagePack; YAML and pickle databases
  are rejected with rebuild guidance.

## Design and compatibility decisions

### YAML and JSON

- `msgspec[yaml]` is now declared and installed for Python 3.15. Check
  distribution availability for supported platforms. The YAML extra installs
  PyYAML: removing
  `pyyaml` as a **direct** dependency does not remove it transitively. Verify
  msgspec's actual safe loader/dumper and C-accelerated fallback behavior for
  the chosen version; do not promise a speedup or a particular backend.
- Characterize existing safe YAML decoding and output with representative SDE
  files before replacing wrappers. Check non-string and nested keys, scalar
  resolution (including booleans, nulls and dates), aliases, Unicode, ordering,
  malformed input, and unsafe tags. Preserve user-facing output semantically
  except for the approved type conversions accompanied by stderr warnings;
  identify any intentional formatting changes.
- Preserve JSONL streaming, `_key` extraction, duplicate-key behavior,
  top-level mapping checks, and actionable file/line errors. msgspec JSON
  produces bytes; keep existing APIs returning strings where required, and
  verify pretty-printed reports/exports and trailing newlines where applicable.
- Untyped decoding is not schema validation. Use typed decode or
  `msgspec.convert` at existing validation boundaries; do not accidentally
  impose a new fixed SDE record schema on raw datasets.

### Metadata and reports

- Prefer retaining existing dataclasses and using typed decode/`convert` over
  replacing them with `Struct` unless measurements or a specific requirement
  justify changing public types. Check nested and recursive dataclasses,
  enums, defaults, required fields and unknown fields. Direct construction
  alone is not validation.
- Compare Pydantic's current accepted inputs and errors with msgspec's strict
  defaults. Use lax conversion only where tests establish it is needed; do not
  assume it is identical to Pydantic. Preserve `serialize(indent=...)` return
  type and report JSON shape, and ensure existing report JSON remains readable.
  Decide and document any deliberate error-type or validation changes.
- Leave settings loading and its dependencies in place. Assess alternatives to
  `pydantic-settings` in a separate issue, not as part of this migration.

### SQLite format and existing databases

MessagePack is the leading candidate for replacing pickle because it supports
binary data and non-string map keys; it is not automatically lossless for all
Python objects. Untyped round trips can change types (for example dates,
tuples, or sets), and MessagePack integer range is limited to
`[-2**63, 2**64 - 1]`. JSON object keys are strings; integer keys in YAML
records, including nested keys, cannot generally be recovered without schema
information. JSON also cannot faithfully represent non-finite floats. Measure
against actual SDE data, not just simple records.

The agreed policy for **new databases**, contingent on MessagePack proving
suitable:

| SDE source | Allowed record formats | Default |
| --- | --- | --- |
| YAML | `msgpack` | `msgpack` |
| JSONL | `json` or `msgpack` | `json` |

`json` means UTF-8 JSON bytes stored in the SQLite record BLOB, not a separate
binary JSON encoding. Reject `json` for YAML sources even if a particular
dataset appears safe: integer keys and other types may be lost. Reject `yaml`
for either source; YAML is no longer a database format. Validate the
combination at both CLI and
programmatic database-creation boundaries, before writing records or leaving a
partially populated database; report the source and supported formats. Keep
source variant and storage format as separate metadata fields, but enforce
the permitted combinations. If MessagePack cannot round-trip the actual data,
stop and revisit the design instead of silently falling back to pickle or JSON.

Record the selected format in `DatabaseSettings` and update all read/write,
pagination, CLI option/help, error and protocol paths. Do not silently label
old bytes as MessagePack.

Reject existing pickle and YAML databases with a clear rebuild-from-original-SDE
message; never automatically unpickle or overwrite them. Their removal is an
accepted breaking change. If conversion
of trusted legacy databases is later required, separately design and approve
an explicit opt-in offline tool, warning that pickle loading can execute code
and requiring a backup and verified output.

Keep existing JSON databases readable, including those created from YAML
sources; do not imply that previously lost types can be recovered. The
prohibition on YAML-source/JSON applies to new databases. Define compatibility
with older application versions and do not silently fall back on unknown or
corrupt formats.

## Implementation sequence

1. **Baseline and decisions.** Inventory public consumers and active scripts;
   capture existing behavior and run focused baseline tests. Confirm any
   further breaking changes.
   Gather representative YAML and JSONL inputs, including both key types and
   nested integer-keyed mappings.
2. **Compatibility spike.** With approved dependencies, compare current and
   msgspec decoders, report validation, and round trips
   across representative fixtures and, when available, full local SDE files.
   Record actual Python value types and unsupported values. Resolve mismatches
   explicitly before changing production paths.
3. **Models.** Add focused failing tests for established contracts; migrate
   metadata and report validation/serialization. Keep directory/ZIP metadata,
   report JSON, and public dataclass interfaces consistent.
4. **Input/output paths.** Migrate YAML loaders and emitters and applicable
   JSON/JSONL calls, reusing existing helpers where appropriate. Preserve
   streaming and command output contracts; update active fixture generators
   and tests, and resolve the legacy script's disposition explicitly.
5. **Database.** Add and test MessagePack serializers for both record-key
   types; update format dispatch on every write and read path, defaults,
   metadata, error handling, and legacy database handling according to the
   agreed policy. Enforce the allowed source/format combinations.
6. **Dependencies and documentation.** Retain `pydantic-settings` and any
   direct Pydantic dependency still needed for settings. Remove direct PyYAML
   only after project-owned uses are addressed; keep any independently needed
   dependencies. Update `pyproject.toml` and `uv.lock`
   using `uv`, then update CLI help, README, packaged docs and changelog for
   supported formats, defaults, compatibility, and rebuild instructions.
7. **Verify and benchmark.** Run focused tests first, then the full suite and
   lint/format checks. Compare old/new performance and correctness on the
   same local inputs; investigate regressions or type differences before
   declaring the migration complete.

## Verification checklist

- [ ] Metadata: directory and ZIP inputs for both variants, missing/duplicate
  metadata, required/invalid values, coercion and enums.
- [ ] Reports: old JSON fixtures decode, nested/recursive report round trips,
  defaults, missing/invalid fields, string return type and indentation.
- [ ] Settings loading remains unchanged, including environment and dotenv
  configuration, explicit overrides and path handling.
- [ ] YAML/JSONL: real fixtures plus malformed and non-mapping inputs, unsafe
  YAML tags, nested integer/string keys, scalar types, Unicode and streaming.
  Compare parsed values **and types**, not only equality or serialized bytes.
- [ ] Database: int/str record keys and nested mixed keys for each supported
  format, metadata, counts, single/multiple/page queries, CLI create/browse,
  corrupt payloads and unknown formats. Test each source/format combination
  and default, rejecting YAML/JSON and YAML storage at creation boundaries
  without partial writes. Verify old JSON remains readable and reject legacy
  YAML and pickle with rebuild guidance. Reject unsupported data explicitly
  rather than silently changing it.
- [ ] Full representative YAML and JSONL datasets: compare source and queried
  values/types recursively, record counts, metadata and key types; include
  MessagePack integer limits and observed special types. Document any
  unsupported or intentionally lossy input before release.
- [ ] Benchmark load time, database size, memory, full scans and random/page
  reads with identical SDE build, input, machine and settings; record repeated
  runs and baseline. No performance threshold is assumed without agreement.
- [ ] Run `uv run pytest`, `uv run ruff check`, and
  `uv run ruff format --check` after targeted tests. Search for remaining
  project-owned Pydantic, direct PyYAML, YAML wrapper, and pickle references;
  distinguish retained settings usage, intentional documentation and
  third-party transitive dependencies.

## References

- [msgspec usage and typed decoding](https://msgspec.dev/usage)
- [msgspec supported types and protocol differences](https://msgspec.dev/supported-types)
- [msgspec API](https://msgspec.dev/api)
- [MessagePack specification](https://msgpack.org/)
