# Implement settings-driven construction APIs

## Status and goal

Issue #61 is to provide small public factories that turn one resolved
`EveSDSettings` snapshot into the existing `SdeClient` and `SdeDatabase`
operations:

```python
settings = get_settings()
settings = initialize_settings(settings)

with create_sde_client(settings) as client:
    with open_sde_database(settings) as database:
        ...

with init_sde_database(settings) as database:
    ...
```

Keep the factories as narrow mappings. They must not initialize settings,
logging, parent directories beyond an explicitly selected constructor, HTTP
network activity, downloads, or storage synchronization. Preserve direct
`SdeClient(...)` and `SdeDatabase.init/open/create(...)` construction for
custom tenants and paths.

## Existing behavior to build on

- `EveSDSettings` in `src/pfmsoft/eve_sd/settings.py` resolves:
  `application_directory`, `sde_database_file`, `logging_directory`,
  `default_tenant`, `log_level`, `sde_service_root_url`,
  `sde_release_url`, and `sde_latest_release_manifest_url`.
- `get_settings()` validates and returns a snapshot without creating files.
- `initialize_settings(settings)` creates application/config/logging
  resources and reloads settings. It must remain separate from construction.
- `SdeClient` accepts `tenant` and `service_root_url`, owns a newly created
  HTTP client, and does not make a network request during construction.
- `SdeDatabase.init(path, tenant=...)` creates an empty no-clobber database.
- `SdeDatabase.open(path, tenant=...)` requires an existing database and
  validates tenant and format metadata.
- `SdeDatabase.create(...)` is the separate seeded convenience operation.
  Do not add a settings factory for seeded creation or file stores in this
  issue.
- The package root exports existing public Python API classes and functions
  from `pfmsoft.eve_sd.__init__`.

## Proposed public API

Add and export:

```python
def create_sde_client(settings: EveSDSettings) -> SdeClient:
    ...

def open_sde_database(settings: EveSDSettings) -> SdeDatabase:
    ...

def init_sde_database(settings: EveSDSettings) -> SdeDatabase:
    ...
```

Recommended mappings:

| Factory | Existing operation | Settings fields |
| --- | --- | --- |
| `create_sde_client` | `SdeClient(...)` | `default_tenant`, `sde_service_root_url` |
| `open_sde_database` | `SdeDatabase.open(..., tenant=...)` | `sde_database_file`, `default_tenant` |
| `init_sde_database` | `SdeDatabase.init(..., tenant=...)` | `sde_database_file`, `default_tenant` |

Do not add a combined client/database facade, a settings `create` method, or
automatic seeded database creation.

The settings release and latest-manifest URL fields represent resolved service
configuration, but `SdeClient` derives its tenant endpoint from
`service_root_url` and `tenant`. Verify that `_create_runtime_settings()` keeps
the tenant-derived URL fields consistent with `config.default_tenant` rather
than retaining the default tranquility constants. This is required for a
resolved settings snapshot to be internally consistent, not a change to
settings precedence or validation.

## Implementation steps

1. Choose a small dedicated public implementation module, recommended as
   `src/pfmsoft/eve_sd/factories.py`, unless existing package structure shows
   a clearer owner. Keep imports and circular-dependency behavior simple.
2. Implement `create_sde_client(settings)` by calling `SdeClient` with the
   resolved tenant and service root URL. Do not inspect or create files and do
   not perform a request.
3. Implement `open_sde_database(settings)` by calling
   `SdeDatabase.open(settings.sde_database_file, tenant=settings.default_tenant)`.
   This retains missing-file, tenant-mismatch, format, connection, and
   context-manager behavior from the direct constructor.
4. Implement `init_sde_database(settings)` by calling
   `SdeDatabase.init(settings.sde_database_file, tenant=settings.default_tenant)`.
   This retains no-clobber and parent-directory behavior.
5. Add concise Google-style docstrings, complete type annotations, and package
   exports in `pfmsoft.eve_sd.__init__.__all__`. Export `EveSDSettings` from the
   package root only if it is already intended to be part of this public API;
   otherwise document and test importing it from `pfmsoft.eve_sd.settings`.
6. Verify tenant-derived settings URLs with the existing settings snapshot
   implementation. Derive `sde_release_url` and
   `sde_latest_release_manifest_url` from the resolved tenant and service root,
   using the existing URL encoding or quoted-tenant conventions where
   appropriate.
7. Do not alter `SdeDatabase.create`, `SdeClient` constructor ownership,
   direct constructor behavior, or file-store APIs.

## Test plan

Use Red/Green methodology and mock all external dependencies.

Add focused maintained tests, preferably a new
`tests/pfmsoft/eve_sd/test_factories.py` and the relevant settings test cases.

### Client factory

- Construct a snapshot with a non-default tenant and custom service root.
- Assert `create_sde_client(settings)` has the exact tenant and normalized
  service root.
- Assert no HTTP request occurs during construction.
- Assert the returned client is caller-owned or closes only its self-created
  HTTP client according to existing `SdeClient` context-manager behavior.
- Add a close/context-manager test that confirms the direct-construction
  ownership contract remains intact.

### Open database factory

- Initialize a database using a settings snapshot's tenant and path, close it,
  then open it through `open_sde_database(settings)`.
- Assert the returned database path and tenant match the settings snapshot.
- Assert context-manager close behavior matches `SdeDatabase.open`.
- Assert tenant mismatch raises `TenantMismatchError`.
- Assert a missing database raises `DatabaseError` and is not created.

### Init database factory

- Initialize through `init_sde_database(settings)` and assert the tenant,
  path, and empty database state.
- Assert repeated initialization raises `FileExistsError` and does not
  overwrite database bytes.
- Assert nested missing parents are created.
- Assert a settings snapshot does not create or initialize application files
  before `initialize_settings()` is called.

### Settings consistency

- Add a test where `get_settings(application_directory)` loads a non-default
  configured tenant and asserts the resolved tenant and tenant-derived release
  URLs remain consistent.
- Preserve existing tests for packaged defaults and invalid configuration.

### Public API

- Assert the factories are importable from `pfmsoft.eve_sd` and appear in
  `__all__`.
- Test package type/API imports rather than relying only on implementation
  module imports.

## Documentation

Update `README.md` Python API examples:

- Add the resolved-settings example using `create_sde_client`,
  `open_sde_database`, and `init_sde_database`.
- Keep direct-construction examples for custom paths and tenants.
- Explain that `get_settings()` does not mutate the filesystem and
  `initialize_settings()` is a separate standalone-resource setup.
- State that open does not create and init refuses an existing database.
- State that client construction does not download or make network requests.
- Do not present the factories as a seeded-create or aggregate lifecycle API.

Update the `Unreleased` section in `CHANGELOG.fragment.md` with this public
API addition and the release/version follow-up. Keep README and changelog
language source-neutral and explicit about no-clobber semantics.

## Release scope

Implementation and release are separate operations. After merge and normal
project review, prepare a tagged release using the repository workflow. The
plan should make the public API usable from an installed tagged version rather
than relying on a private downstream mapping.

Before release preparation:

- Complete a PR with focused commits and tests.
- Run the maintained suite and quality checks.
- Update any release documentation or changelog fragment required by the
  repository workflow.

Use the normal feature/release branch process in
`dev/docs/workflow.md`; do not push protected branches or open a PR without
the normal review process.

## Validation

Run the smallest focused tests first:

```console
uv run pytest tests/pfmsoft/eve_sd/test_settings.py
uv run pytest tests/pfmsoft/eve_sd/test_factories.py
uv run pytest tests/pfmsoft/eve_sd/database/test_facade.py
```

Then run:

```console
uv run ruff check
uv run ruff format --check
uv run pytest
```

Do not install or remove packages; the implementation should require no
dependency changes. Run `uv build` if release packaging is included in the
same implementation cycle.

## Acceptance criteria

- `create_sde_client(settings)` uses the resolved tenant and service root URL
  from the supplied snapshot.
- `open_sde_database(settings)` opens only `settings.sde_database_file`, passes
  `settings.default_tenant` for validation, and preserves missing-file and
  tenant-mismatch errors.
- `init_sde_database(settings)` creates only the configured managed database,
  uses the resolved tenant, and refuses an existing database.
- The factories create no settings/config/logging, network, download, or sync
  side effects beyond existing constructor behavior.
- Returned resources retain direct-construction context-manager and caller
  ownership behavior.
- The functions are type annotated and exported from the package root.
- README examples and the Unreleased changelog entry describe the public API.
- Focused tests pass and the full maintained suite remains green.
