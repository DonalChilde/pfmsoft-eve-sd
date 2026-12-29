# CLI reference

The standalone `eve-sd` command works with remote releases, SQLite databases,
and file stores. Run `eve-sd --help` or `eve-sd COMMAND --help` for the
current options and defaults. The global `--application-directory` option
must precede the command; `--version` exits before initialization.

Commands produce JSON on stdout and operational errors and progress on
stderr. See [settings and output](operations.md#output-and-settings).
Examples in the guides assume a POSIX-compatible shell, network access where
noted, and fresh writable paths.

## Remote and download

| Command | Purpose |
| --- | --- |
| `remote tenants` | List available tenants. |
| `remote releases` | List retained releases for a tenant. |
| `remote release` | Show the complete manifest for `latest` or a release ID. |
| `download` | Download all JSONL and schema assets into a complete release directory. |

`download --to DIR` refuses to replace an existing release directory. See
[download and offline sync](releases.md) for directory layout and tenant
limitations.

## SQLite: `db`

Omit `--db` to select the application-managed database or supply a path. Except
for `init` and `create`, commands require an existing eve-sd database.
Both `db create` and `store create` require exactly one source: `--download`
or `--from DIR`.

| Command | Purpose |
| --- | --- |
| `db init` | Create an empty, tenant-bound database. |
| `db create` | Create and seed a database from `--download` or `--from DIR`. |
| `db sync` | Update from remote latest or a complete local release. |
| `db freshness` | Compare dataset membership and versions with a target. |
| `db releases` | List retained releases. |
| `db release` | Show the stored manifest. |
| `db datasets` | List dataset and index metadata. |
| `db schema` | Show a dataset's stored schema. |
| `db models` | Generate model packages and optionally exercise them. |
| `db count` | Count records in a dataset. |
| `db get` | Look up one record by its declared key, with optional localization. |
| `db records` | Return ordered `[key, record]` pairs, with optional localization. |
| `db rollback` | Activate an earlier retained release without removing history. |
| `db retain` | Preview or apply retention for an inclusive release range. |

See [SQLite queries](storage.md), [models](models.md), and
[release history](operations.md#manage-release-history). Retention is a
preview unless `--apply` is passed; coordinate it with all database queries.
`db get` and `db records` accept `--localized` with one of `de`, `en`, `es`,
`fr`, `ja`, `ko`, `ru`, or `zh`. Localized fields use the selected language,
then English; fields with neither translation become `None` when optional or
`"NotAvailable"` when required.

`db models` and `store models` accept `--localized` as an on/off flag to
generate [localized models](models.md#generate-localized-models). With
`--exercise` and `--localized`, `--exercise-language` selects the language to
exercise; the default is `en`.

## File store: `store`

All commands select a directory with `--store PATH`. Unlike SQLite, this
backend does not support indexed lookups, counts, paging, or retention.

| Command | Purpose |
| --- | --- |
| `store init` | Create an empty, tenant-bound store. |
| `store create` | Create and seed a store from `--download` or `--from DIR`. |
| `store sync` | Update from remote latest or a complete local release. |
| `store freshness` | Compare dataset membership and versions with a target. |
| `store releases` | List retained releases. |
| `store release` | Show the stored manifest. |
| `store datasets` | List dataset and schema metadata. |
| `store schema` | Show a dataset's stored schema. |
| `store models` | Generate model packages and optionally exercise them. |
| `store rollback` | Activate an earlier retained release. |
| `store verify` | Check recorded sizes and digests for stored assets. |

See the [file-store guide](getting-started.md#file-store-sequential-reads)
and [Python iterator](api.md#file-store-python-api). Verification detects
changes relative to locally recorded digests; it does not authenticate or
repair data. `store verify --dataset` limits asset hashing, but metadata,
paths, existence, and sizes are checked for every dataset in the selected
release. Opening the store also validates its current release. File-store
rollback verifies the target manifest and reads all its data and schema
assets in full before switching; an integrity failure leaves the current
release unchanged.
