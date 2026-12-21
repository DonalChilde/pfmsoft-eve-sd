# Replace pydantic-settings with python-dotenv and msgspec

## Goal

Replace `pydantic-settings` and the remaining direct Pydantic use in
[`settings.py`](../../src/pfmsoft/eve_sd/settings.py) with explicit dotenv
loading, the shared
[`toml_config` snippet](../../src/pfmsoft/eve_sd/snippets/toml_config.py), and
msgspec validation. Keep the existing runtime settings interface stable where
practical, preserve environment and dotenv behavior, and add these useful
user-facing configuration paths:

- a `default_tenant` setting loaded from TOML; explicit `--tenant` CLI
  options still win;
- a validated `log_level` setting for the standalone application's file
  logging;
- a standalone `eve-sd --application-directory PATH` option that selects the
  application and logging directories before settings initialization.

This plan does not replace unrelated uses of msgspec or change endpoint,
database, file-store, or download behavior except where required to consume
the new default tenant.

## Current state

- [`settings.py`](../../src/pfmsoft/eve_sd/settings.py) is the only
  project-owned Pydantic or `pydantic-settings` consumer.
- `ApplicationSettingsPydantic` currently reads only
  `PFMSOFT_EVE_SD_APPLICATION_DIRECTORY`. Process environment and the two
  dotenv sources override the platform application-directory default;
  characterize and test the exact precedence between `.env` and `.env.dev`
  before replacing it.
- `get_settings()` currently resolves the path, creates it and its `logs`
  child, and returns the runtime `EveSDSettings` dataclass. Runtime endpoint
  URLs are code constants rather than settings.
- The standalone root callback in
  [`main_typer.py`](../../src/pfmsoft/eve_sd/cli/main_typer.py) initializes
  settings and logging. The reusable CLI app deliberately does neither.
- CLI commands and `SdeClient` currently default their tenant independently
  to `DEFAULT_TENANT`. A stored database or file store remains tenant-bound;
  the new setting changes only an omitted CLI tenant, not an existing
  storage target's tenant.
- `msgspec` is already a direct dependency. `python-dotenv` is currently
  present only through `pydantic-settings` and must become a direct
  dependency. The migration should remove both direct `pydantic` and direct
  `pydantic-settings` dependencies after the settings consumer is gone.
- The vendored
  [`toml_config` snippet](../../src/pfmsoft/eve_sd/snippets/toml_config.py)
  owns the cross-PFMSoft file lifecycle: `load_config`, exclusive
  initialization, timestamped backups, atomic replacement, and reset. Use
  that API rather than duplicating `tomllib` loading or file-management
  behavior in `settings.py`.
- Package a UTF-8 text resource containing the default TOML. Its comments are
  user-facing documentation, so initialization and reset must write the
  resource text verbatim rather than serializing a msgspec object.

## Comparison with the PFMSoft family template

The settings loader in
[`DonalChilde/pfmsoft-namespace-project-template`](https://github.com/DonalChilde/pfmsoft-namespace-project-template)
is the baseline pattern for this migration:

| Concern | Adopt from the template |
| --- | --- |
| Config model | Frozen, keyword-only msgspec `Struct` with unknown fields forbidden and strict conversion |
| Loading errors | Dedicated `SettingsError` boundary for validation, TOML, resource, and filesystem errors |
| Defaults | Packaged `default_config.toml`, validated by the same schema |
| Missing config | `get_settings()` uses validated resource defaults without creating files |
| Initialization | Separate `initialize_settings()` creates directories/config and reloads settings |
| Dotenv scope | Only the application-directory environment value; no environment overrides for TOML fields |
| Dotenv order | Merge `.env`, then `.env.dev`; process environment is checked first |
| Logging | Pass validated root level to `setup_logging`; handler thresholds remain fixed |
| CLI | Typer root option resolves the directory, then inspect/initialize/configure; eager version exits early |

This plan adds only the eve-sd-specific `default_tenant`, the existing richer
runtime `EveSDSettings` fields, and an explicit reset helper backed by the
standard snippet. It does not add a settings hierarchy or environment
overrides beyond the family pattern.

## Recommended configuration contract

Use `config.toml` in the resolved application directory:

```toml
# Default tenant for commands that omit --tenant.
default_tenant = "tranquility"

# Minimum root logging level. Handlers still apply their own thresholds:
# INFO for the info log, WARNING for the warning log, CRITICAL for console.
# Allowed values: DEBUG, INFO, WARNING, ERROR, CRITICAL
log_level = "INFO"
```

Follow the family template convention: process environment and dotenv values
are used only to select the application directory. Do not introduce
`PFMSOFT_EVE_SD_DEFAULT_TENANT` or `PFMSOFT_EVE_SD_LOG_LEVEL`; TOML is the
single source for those user-editable fields. Explicit CLI options such as
`--tenant` remain higher-precedence runtime overrides.

The validator accepts the five documented uppercase Python logging names.
Lowercase and unknown values are configuration errors rather than implicitly
normalized.

Select the application directory first from the explicit CLI/function
argument, prefixed environment/dotenv value, or platform default. The TOML path
is then always `<application_directory>/config.toml`; do not add a separate
config-file override or search parent/current-working directories.

Keep settings inspection side-effect free, matching the family template:
`get_settings()` reads and validates existing `config.toml`, or validates and
uses the packaged template in memory when the file is absent, but creates
nothing. Add `initialize_settings(settings)` to create the application
directory, initialize a missing `config.toml`, create the logging directory,
and reload authoritative settings.

Initialize a missing file with the shared snippet's `initialize_config`
operation and a packaged `default_config.toml` resource. Initialization must
be exclusive: never replace a file that appears concurrently. Use
`reset_config` for an intentional reset workflow with the same resource so
existing content is backed up and atomically replaced; ordinary inspection or
initialization must not reset or replace a valid configuration file.

Load the resource through `importlib.resources.files(...)` and
`read_text(encoding="utf-8")`, following the project's existing packaged-text
resource pattern. Name it `default_config.toml` and keep it beside the
settings package, as the family template does, and verify that the built wheel
contains it. Expose a small loader function that returns both verbatim text
and the validated configuration, and test the resource's TOML and explanatory
comments.

Resolve the application directory in this precedence order, highest first:

1. explicit function or CLI arguments;
2. process environment variables;
3. merged `.env` then `.env.dev` values, so `.env.dev` has the same
   later-file-wins behavior as the template;
4. platform application-directory default.

Resolve TOML user settings from the selected `config.toml`, or from the
packaged template if it is absent. Schema defaults cover omitted TOML fields;
environment variables do not override them. Explicit `--tenant` is resolved
at the command boundary rather than merged into `config.toml`.

`--application-directory` is an explicit argument and therefore overrides
`PFMSOFT_EVE_SD_APPLICATION_DIRECTORY` from all lower-precedence sources.
`--tenant` similarly overrides `default_tenant`.

Use `toml_config.load_config` to parse TOML and a msgspec-backed validator to
create an `ApplicationConfig` `msgspec.Struct`. Use `frozen=True`,
`kw_only=True`, and `forbid_unknown_fields=True`, and validate with
`msgspec.convert(..., strict=True)`. Define a `LogLevel` literal alias and a
`SettingsError` derived from `ValueError` at the settings boundary. Retain
`EveSDSettings` as the public resolved runtime dataclass.

Reject unknown TOML fields, non-string tenant values, blank tenant values, and
invalid log levels with actionable errors identifying `config.toml`. Preserve
and annotate the snippet's `tomllib.TOMLDecodeError` and file errors with the
path as needed. The packaged default is validated by the same schema; a
missing or invalid package resource is an explicit startup error, never a
silent fallback. The default tenant is a syntactic configuration value; do
not claim that it has been discovered from the remote service until a
request is made.

## Bootstrap and runtime design

Separate settings work into short, testable functions:

- discover and decode dotenv values without mutating `os.environ`;
- resolve the application-directory bootstrap setting;
- derive `<application_directory>/config.toml`;
- if the file exists, load it through `toml_config.load_config`;
- otherwise load and validate the packaged default TOML text resource in
  memory;
- validate the resulting configuration with msgspec;
- resolve the runtime `EveSDSettings` without filesystem mutation;
- initialize directories and `config.toml` later through
  `initialize_settings`.

`ApplicationSettingsPydantic` should be removed, not retained as a
compatibility wrapper. Code that only needs the runtime settings should keep
using `EveSDSettings` and `get_settings()`.

Add `default_tenant` and `log_level` to `EveSDSettings`, populated by the
resolved configuration. Represent `log_level` with a constrained typed alias
or Literal rather than an arbitrary string. Give both fields dataclass defaults
so existing embedding code that directly constructs `EveSDSettings` remains
compatible. Keep `DEFAULT_TENANT` as the backward-compatible fallback for
direct Python use and as the TOML default. Keep service root URLs and release
URLs outside this configuration migration.

Pass `settings.log_level` to `setup_logging`. Change `setup_logging` to accept
the validated level and use it for the root logger only, as in the family
template. Keep the info handler at `INFO`, warning handler at `WARNING`, and
console handler at `CRITICAL`. A lower root level therefore allows additional
records to reach the configured handlers, but the handler thresholds remain
the final filter. The resource comments must explain that `DEBUG` does not
enable output on the default INFO-and-higher handlers.

The standalone root callback should declare a `Path | None`
`--application-directory` option. Typer parses this option before the callback
body calls:

```python
settings = get_settings(application_directory=application_directory)
settings = initialize_settings(settings)
setup_logging(log_dir=settings.logging_directory, log_level=settings.log_level)
```

No filesystem or logging initialization may occur before the explicit path and
configuration have been inspected and validated. An eager `--version` option
should, following the template, print the version and exit before either
settings phase. The reusable
[`cli/app`](../../src/pfmsoft/eve_sd/cli/__init__.py) must not acquire this
option or initialize settings itself; embedding hosts continue to provide an
`EveSDSettings` object under `SETTINGS_KEY`.

For standalone commands that omit `--tenant`, resolve the tenant from host
settings when available and otherwise fall back to `DEFAULT_TENANT`. Change
Typer tenant options to represent omission, resolve the value before
constructing clients or storage, and retain the existing option names,
help, and explicit argument behavior. Python callers constructing
`SdeClient` directly continue to receive `DEFAULT_TENANT` unless they pass
a tenant.

## Implementation sequence

1. **Characterize the existing loader.** Add focused tests with isolated
   working directories and monkeypatched environment variables. Record the
   current precedence of environment, `.env`, `.env.dev`, and the code
   default; relative-path behavior; whitespace and invalid-path handling; and
   repeated `get_settings()` calls. Inventory every tenant default and client
   construction in the CLI.
2. **Define failing settings tests.** Cover side-effect-free inspection using
   packaged defaults, absent config initialization, existing config
   preservation, concurrent/existing-file preservation, malformed TOML,
   unknown fields, wrong types, blank tenants, invalid log levels, and
   application-directory precedence. Verify a missing or invalid packaged
   resource fails without creating files, initialization preserves packaged
   comments exactly, and reset backs up the previous file before writing the
   same template. Cover path expansion and resolution, file-versus-directory
   errors, and reload after initialization. The snippet's own lifecycle unit
   tests stay authoritative; settings tests should focus on integration with
   it.
3. **Implement source loading.** Replace the Pydantic model with python-dotenv
   loading, `toml_config.load_config`, a family-style `ApplicationConfig`
   msgspec struct, and separate `get_settings`/`initialize_settings` phases.
   Add a Python-only `reset_settings_config` helper that resolves the
   application directory
   without loading the current TOML, then calls `toml_config.reset_config`
   with the packaged default text and returns the backup path. This gives
   callers a recovery path for malformed configuration without automatically
   resetting it during normal startup. Reset creates a missing application
   directory, validates the packaged template first, and does not initialize
   logging. Wrap `msgspec.ValidationError`, TOML decode errors, and relevant
   filesystem errors in a clear settings-level error or `ValueError` without
   masking the source or bypassing the snippet's lifecycle guarantees.
4. **Implement initialization and standalone path selection.** Add the
   `--application-directory` root option in `main_typer.py` and pass it to
   `get_settings`, then pass the resolved settings to `initialize_settings`
   before logging setup. Test the standalone callback and command invocation;
   verify explicit CLI input wins over environment and dotenv, the resolved
   log level reaches `setup_logging`, `--version` exits before initialization,
   and no filesystem or logging initialization happens on a settings error.
5. **Wire the tenant default.** Resolve omitted `--tenant` values from the
   current `EveSDSettings`, while preserving explicit options and embedding
   hosts. Cover remote listing, download, database create/init, and file-store
   create flows. Do not silently change the tenant of an existing target.
6. **Update dependencies.** Declare `python-dotenv` directly, retain `msgspec`,
   and remove direct `pydantic` and `pydantic-settings`. Run `uv` to update
   `uv.lock` only after the dependency edit and test baseline are ready.
7. **Update documentation and examples.** Document TOML keys, config-file
   location, commented template content, allowed log levels, precedence,
   dotenv/environment names, the standalone path override, and `--tenant`
   precedence in the README. Explain that initialization/reset use a packaged
   UTF-8 text resource and lifecycle operations use the standard
   `toml_config` behavior. Update the Unreleased changelog. Cross-reference
   this plan from
   [`change-to-msgspec.md`](change-to-msgspec.md), where that older prompt
   currently says to retain `pydantic-settings`.
8. **Verify removal.** Search for project-owned Pydantic references and
   confirm no import or dependency remains. Run focused tests first, followed
   by the full test, lint, and format checks.

## Compatibility and error-policy decisions

- The public `get_settings(application_directory=...)` Python call remains
  valid and its explicit argument wins over every file and environment
  source. It changes intentionally from filesystem initialization to
  side-effect-free inspection. Callers that previously depended on directory
  creation must use `initialize_settings(get_settings(...))`; the standalone
  CLI handles both phases.
- Existing `.env` and `.env.dev` application-directory configuration must
  behave as before. Do not broaden environment-variable support accidentally
  by accepting values for tenant or log level.
- A missing `<application_directory>/config.toml` is represented by validated
  packaged defaults during inspection and initialized from that text only
  during the explicit initialization phase. Malformed, invalid, or unreadable
  configuration fails; a bad file must not be reset as a side effect of
  ordinary loading.
- The packaged template is the single source for default config text. Do not
  duplicate its comments or serialized content in Python.
- `log_level` affects standalone file logging only. Explicitly created
  embedders still own their logging configuration.
- `default_tenant` is not applied when a CLI command receives an explicit
  `--tenant`, and it does not override a tenant persisted in an existing
  database or file store.
- Reusable CLI embedding remains independent of filesystem settings loading.
  Hosts can provide an `EveSDSettings` instance with a tenant, but mounting
  the reusable app must not call `get_settings()` or `setup_logging()`.
- Do not store secrets in the proposed TOML document. The migration does not
  introduce network credentials or private deployment configuration.
- Keep endpoint URL constants in code. The migration is intended to reduce
  dependencies and add practical operational defaults, not to make arbitrary
  service endpoints configurable.

## Verification checklist

- [ ] Baseline settings behavior is captured before production changes.
- [ ] Process environment has the intended precedence over dotenv for the
  application directory; tenant and log level come from TOML only.
- [ ] Existing `.env` and `.env.dev` ordering is preserved or any deliberate
  difference is documented and approved.
- [ ] `eve-sd --application-directory PATH` works before initialization and
  overrides environment and dotenv values.
- [ ] `get_settings` performs no filesystem mutation; invalid explicit
  application paths fail before initialization or logging.
- [ ] Settings initialize missing TOML through the shared snippet and preserve
  any existing file without replacement; initialized bytes equal the packaged
  text template including comments.
- [ ] A packaged UTF-8 `default_config.toml` resource is valid TOML and is
  included in built distributions.
- [ ] Reset uses the same packaged text and creates the standard backup before
  atomically replacing the configuration.
- [ ] Malformed, unknown, mistyped, or blank configuration fails with the
  source path and does not trigger reset.
- [ ] Every documented log level validates, invalid names fail clearly, and
  the resolved value configures only the standalone root logger while
  retaining fixed handler thresholds and quiet console output.
- [ ] Missing or invalid packaged defaults fail settings inspection without
  creating the application directory.
- [ ] `--version` exits before settings resolution or filesystem initialization.
- [ ] Config integration uses `toml_config.load_config` and the standard
  lifecycle APIs rather than project-local TOML parsing or backup logic.
- [ ] `default_tenant` affects commands that omit `--tenant`; explicit
  `--tenant` and persisted storage tenants still win in their existing
  validation paths.
- [ ] Direct Python `SdeClient()` behavior remains backward compatible.
- [ ] Embedded reusable CLI behavior remains unchanged and never initializes
  standalone logging or settings.
- [ ] `pydantic` and `pydantic-settings` are absent from project imports and
  direct dependencies; `python-dotenv` is direct.
- [ ] README and changelog describe all new user-visible behavior.
- [ ] Run targeted settings and CLI tests, then `uv run pytest`,
  `uv run ruff check`, and `uv run ruff format --check`.

## Out of scope

- Configuring service-root or release URLs.
- Persisting or changing the tenant of an existing database or file store.
- Adding secrets, credentials, retries, or concurrency settings.
- Migrating unrelated configuration systems or replacing Typer's own parsing.
- Automatically discovering TOML files in parent or current-working
  directories, or introducing an alternate config-file override.
- Maintaining an `ApplicationSettingsPydantic` compatibility layer.
