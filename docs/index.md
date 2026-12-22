# EVE Static Data

`eve-sd` downloads and uses the EVE Online Static Data Export (SDE). Use the
CLI for local release management or the typed Python API in an application.
Python 3.15 or newer is required.

## Find your path

- [Get started](getting-started.md): install, choose a backend, and sync data.
- [Download and sync](releases.md): retain a complete release for offline use.
- [SQLite queries](storage.md): look up, count, or page indexed records.
- [Models](models.md): generate converters and optionally exercise them.
- [Operations and settings](operations.md): configure paths, manage release
  history, and understand retention.
- [CLI reference](cli.md) and [Python API](api.md): find commands and public
  interfaces.
- [Troubleshooting](troubleshooting.md): recover from common failures and
  build these docs locally.

SQLite supports indexed queries; the file store provides sequential,
bounded-memory iteration. Neither backend performs full JSON Schema validation
on sync. See [backend selection](getting-started.md#choose-a-storage-backend).
