# Operations and configuration

## Manage release history

Releases remain available locally until removed. Use IDs from `db releases`
in the following commands:

```bash
eve-sd db rollback --db ./data/sde.db --release OLDER_RELEASE_ID
eve-sd db retain --db ./data/sde.db --current CURRENT_ID --oldest OLDEST_ID
# After reviewing the preview, add --apply to make the changes.
eve-sd db retain --db ./data/sde.db --current CURRENT_ID --oldest OLDEST_ID --apply
```

Rollback verifies an earlier retained release and makes it current without
deleting history. Retention keeps the inclusive range from `--oldest` through
`--current`, makes `--current` active, and removes releases outside the range.
Releases are ordered by UTC release date and then release ID. Retention is a
preview unless `--apply` is provided; it removes dataset content and schemas
only when no retained release references them. Removed snapshots may no longer
be available from the upstream service.

Do not run database queries while a retention action is in progress. Ensure
queries from all processes have finished before starting retention, and wait
for it to finish before starting new queries. This coordination is the caller's
responsibility; eve-sd does not enforce it.

## Output and settings

Commands write JSON results to stdout; errors and download progress go to
stderr, so stdout can be redirected directly to a JSON file:

```bash
eve-sd db sync --db ./data/sde.db > sync-report.json
eve-sd download --to ./downloads --quiet
```

Use `--quiet` or `-q` on `download` to suppress its progress. Commands producing JSON
accept `--indent`: the default is 2 spaces, `--indent 0` produces a single
line with separator spaces, and a negative value such as `--indent -1`
produces compact JSON. Run `eve-sd COMMAND --help` for command options.

The standalone CLI creates an application directory, a `logs` subdirectory,
and a commented `config.toml` file. Use
`eve-sd --application-directory PATH COMMAND` to select the directory for one
invocation, or set `PFMSOFT_EVE_SD_APPLICATION_DIRECTORY` in the environment
or a `.env` or `.env.dev` file in the current directory. The explicit option
has highest precedence, followed by the process environment, `.env.dev`,
`.env`, and the platform default.

The default database for standalone `db` commands is
`<application-directory>/sde_db.sqlite`. Omitting `--db` selects this managed
file; passing `--db PATH` selects the supplied file instead without changing
the application directory. The standalone entry point still initializes the
application directory, configuration, and logging when `--db` is provided.
Embedded hosts must provide `EveSDSettings` when a database command omits
`--db`. When `--tenant` is omitted, commands use the host's configured default
if settings are provided; otherwise they fall back to `tranquility`.

The TOML file configures the tenant used when a command omits `--tenant` and
the standalone root logging level:

```toml
default_tenant = "tranquility"
log_level = "INFO"
```

`log_level` accepts `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. File and
console handlers retain their own thresholds, so this setting filters at the
root logger before those thresholds are applied. Tenant and log-level values
come only from `config.toml`; explicit `--tenant` options override the
configured tenant. Existing databases and file stores remain bound to their
stored tenant.

`eve-sd --version` prints the version without resolving or initializing
application settings. The standalone CLI uses the fixed SDE service URL
`https://sde.evetech.net/`; it is not configurable through `config.toml`.
Direct Python callers can supply `service_root_url` to `SdeClient`. Requests
identify the application with its configured User-Agent.
