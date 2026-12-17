# Replace pydantic-settings with python-dotenv and msgspec

## Goal

Replace `pydantic-settings` and the remaining direct Pydantic use in
[`settings.py`](../../src/pfmsoft/eve_sd/settings.py) with explicit dotenv
loading, the shared
[`toml_config` snippet](../../src/pfmsoft/eve_sd/snippets/toml_config.py), and
msgspec validation. Keep the existing runtime settings interface stable where
practical, preserve environment and dotenv behavior, and add two useful
user-facing configuration paths:

- a `default_tenant` setting loaded from TOML and overridable by the
  environment; explicit `--tenant` CLI options still win;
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
- `get_settings()` resolves the path, creates it and its `logs` child, and
  returns the runtime `EveSDSettings` dataclass. Runtime endpoint URLs are
  code constants rather than settings.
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

## Recommended configuration contract

Use `config.toml` in the resolved application directory:

```toml
# Default tenant for commands that omit --tenant.
default_tenant = "tranquility"

# Minimum level written to the rotating information log.
# Allowed values: DEBUG, INFO, WARNING, ERROR, CRITICAL
log_level = "INFO"
```

Allow `PFMSOFT_EVE_SD_DEFAULT_TENANT` in the process environment or either
dotenv file to override TOML. `PFMSOFT_EVE_SD_LOG_LEVEL` may override TOML in
the same way. The validator should accept the five documented uppercase Python
logging names; normalize case only if that behavior is explicitly tested.

Select the application directory first from the explicit CLI/function
argument, prefixed environment/dotenv value, or platform default. The TOML path
is then always `<application_directory>/config.toml`; do not add a separate
config-file override or search parent/current-working directories.

When the application directory is initialized and `config.toml` is absent,
create it with the shared snippet's `initialize_config` operation using a
packaged `default_config.toml.txt` resource. Initialization must be exclusive:
never replace a file that appears concurrently. Use `reset_config` for an
intentional reset workflow with the same resource so existing content is
backed up and atomically replaced; ordinary settings loading must not reset or
modify a valid configuration file.

Load the resource through `importlib.resources.files(...)` and
`read_text(encoding="utf-8")`, following the project's existing packaged-text
resource pattern. Keep it beside the settings package, for example
`src/pfmsoft/eve_sd/default_config.toml.txt`, and verify that the built wheel
contains it. Expose a small loader function and test that the resource is
valid TOML and retains its explanatory comments.

Apply settings in this precedence order, highest first:

1. explicit function or CLI arguments;
2. process environment variables;
3. `.env` and `.env.dev`, preserving the tested order of the current
   pydantic-settings implementation;
4. TOML values;
5. code defaults.

`--application-directory` is an explicit argument and therefore overrides
`PFMSOFT_EVE_SD_APPLICATION_DIRECTORY` from all lower-precedence sources.
`--tenant` similarly overrides `default_tenant`.

Use `toml_config.load_config` to parse TOML and a msgspec-backed validator to
create a small private `msgspec.Struct`. The shared snippet owns TOML syntax
parsing and file errors; the validator owns schema validation. Validate the
merged typed values with msgspec as well, then retain `EveSDSettings` as the
public resolved runtime dataclass.

Reject unknown TOML fields, non-string tenant values, blank tenant values, and
invalid log levels with actionable errors identifying `config.toml`. Preserve
and annotate the snippet's `tomllib.TOMLDecodeError` and file errors with the
path as needed. The default tenant is a syntactic configuration value; do not
claim that it has been discovered from the remote service until a request is
made.

## Bootstrap and runtime design

Separate settings work into short, testable functions:

- discover and decode dotenv values without mutating `os.environ`;
- resolve the application-directory bootstrap setting;
- derive `<application_directory>/config.toml`;
- load the packaged default TOML text resource;
- initialize the default file when absent and load it through
  `toml_config.load_config`;
- overlay prefixed environment and dotenv values;
- validate the resulting configuration with msgspec;
- resolve and initialize the runtime `EveSDSettings`.

`ApplicationSettingsPydantic` should be removed, not retained as a
compatibility wrapper. Code that only needs the runtime settings should keep
using `EveSDSettings` and `get_settings()`.

Add `default_tenant` and `log_level` to `EveSDSettings`, populated by the
resolved configuration. Represent `log_level` with a constrained typed alias
or Literal rather than an arbitrary string. Keep `DEFAULT_TENANT` as the
backward-compatible fallback for direct Python use and as the TOML default.
Keep service root URLs and release URLs outside this configuration migration.

Pass `settings.log_level` to `setup_logging`. Change `setup_logging` to accept
the validated level and use it for the root logger and rotating information
handler. Keep the warning handler at `WARNING` and the console handler at
`CRITICAL`, so the selected level sets the standalone file-logging floor
without making JSON command output noisy. The default `INFO` preserves the
current effective file-logging behavior.

The standalone root callback should declare a `Path | None`
`--application-directory` option. Typer parses this option before the callback
body calls:

```python
settings = get_settings(application_directory=application_directory)
setup_logging(log_dir=settings.logging_directory, level=settings.log_level)
```

No filesystem or logging initialization may occur until `get_settings` has
resolved this explicit path. The reusable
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
2. **Define failing settings tests.** Cover absent config initialization, valid
   TOML, concurrent/existing-file preservation, environment and dotenv
   overrides, malformed TOML, unknown fields, wrong types, blank tenants,
   invalid log levels, and precedence. Verify initialization preserves the
   packaged comments exactly and that reset backs up the previous file before
   writing the same packaged template. Cover explicit application-directory
   precedence, the derived config path, path expansion and `Path` resolution,
   file-versus-directory errors, and side-effect timing. The snippet's own
   lifecycle unit tests stay authoritative; settings tests should focus on
   integration with it.
3. **Implement source loading.** Replace the Pydantic model with python-dotenv
   loading, `toml_config.load_config`/`initialize_config`, a private msgspec
   TOML struct, and an explicit merge/validation pipeline. Add a
   `reset_settings_config` helper that resolves the application directory
   without loading the current TOML, then calls `toml_config.reset_config`
   with the packaged default text and returns the backup path. This gives
   callers a recovery path for malformed configuration without automatically
   resetting it during normal startup. Wrap `msgspec.ValidationError`, TOML
   decode errors, and relevant filesystem errors in a clear settings-level
   error or `ValueError` without masking the source or bypassing the
   snippet's lifecycle guarantees.
4. **Implement standalone path selection.** Add the
   `--application-directory` root option in `main_typer.py` and pass it to
   `get_settings` before logging setup. Test the standalone callback and
   command invocation; verify explicit CLI input wins over environment and
   dotenv, the resolved log level reaches `setup_logging`, and no
   initialization happens on a settings error.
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
  valid. Its explicit argument wins over every file and environment source.
- Existing `.env` and `.env.dev` application-directory configuration must
  behave as before. Do not broaden environment-variable support accidentally
  by accepting unrelated keys.
- A missing `<application_directory>/config.toml` is initialized from default
  packaged text. Malformed, invalid, or unreadable configuration fails
  startup; a bad file must not be reset as a side effect of ordinary loading.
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
- [ ] Process environment has the intended precedence over dotenv, TOML, and
  code defaults.
- [ ] Existing `.env` and `.env.dev` ordering is preserved or any deliberate
  difference is documented and approved.
- [ ] `eve-sd --application-directory PATH` works before initialization and
  overrides environment and dotenv values.
- [ ] Invalid explicit application paths fail before logging or directory
  creation.
- [ ] Settings initialize missing TOML through the shared snippet and preserve
  any existing file without replacement; initialized bytes equal the packaged
  text template including comments.
- [ ] A packaged UTF-8 `default_config.toml.txt` resource is valid TOML and is
  included in built distributions.
- [ ] Reset uses the same packaged text and creates the standard backup before
  atomically replacing the configuration.
- [ ] Malformed, unknown, mistyped, or blank configuration fails with the
  source path and does not trigger reset.
- [ ] Every documented log level validates, invalid names fail clearly, and
  the resolved value configures standalone file logging without changing
  console output behavior.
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
