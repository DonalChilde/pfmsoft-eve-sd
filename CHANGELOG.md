# Changelog

<!-- markdownlint-disable MD024 -->
<!-- Release Instructions
    - Change `Unreleased` to the release tag version.
    - Change the formerly unreleased compare address to the values for `compare/_PREVIOUS_TAG_..._RELEASE_TAG_`.
    - Copy and paste insert the [Unreleased] template to be the first changelog entry.
    - Update the _PREVIOUS_TAG_ value for the new Unreleased entry.
-->

<!-- changelog-begin -->

## [Unreleased](https://github.com/DonalChilde/pfmsoft-eve-sd/compare/v0.6.3...dev) _RELEASE_DATE_ISO_

### Whats Changed in UNRELEASED

_Overview of the changes_

### Added

### Changed

### Deprecated

### Removed

### Fixed

### Security

## [v0.6.3](https://github.com/DonalChilde/pfmsoft-eve-sd/compare/v0.6.2...v0.6.3) 2026-12-28

### Whats Changed in v0.6.3

Added schema-guided localized reads for SQLite and file-store records, and
generated models that match them.

### Added

- Added language selection to SQLite record queries, file-store iteration, and
  the `db get` and `db records` commands.
- Added localized model generation through `generate_models(localized=True)`
  and the `--localized` option of `db models` and `store models`. Exercising
  these models can select a language with `--exercise-language`.

### Changed

- Model exercise reports now use `schema_version` 3 and include a `localized`
  field.
- Generated submodel, enum, and literal type names now start with an uppercase
  letter, such as `Types_Status` instead of `types_Status`. Update code that
  imports the old names.

### Deprecated

### Removed

### Fixed

### Security

## [v0.6.2](https://github.com/DonalChilde/pfmsoft-eve-sd/compare/v0.6.1...v0.6.2) 2026-12-22

### Whats Changed in v0.6.2

Added task-oriented documentation and improved model generation overwrite safety.

### Added

- Added Zensical documentation for installation, storage, the CLI, and Python API.

### Changed

### Deprecated

### Removed

### Fixed

- Model generation no longer modifies symbolic-link or hard-link targets when
  overwriting generated files, and rejects symbolic-link package directories.

### Security

## [v0.6.1](https://github.com/DonalChilde/pfmsoft-eve-sd/compare/v0.6.0...v0.6.1) 2026-12-21

### Whats Changed in v0.6.1

_Overview of the changes_

### Added

- Added `create_sde_client()`, `open_sde_database()`, and
  `init_sde_database()` for constructing managed eve-sd resources from resolved
  `EveSDSettings`.
- Added a commented application `config.toml` with a default tenant and
  validated standalone logging level.
- Added standalone `--application-directory PATH` and `--version` options.
- Added application-managed database support to all `eve-sd db` commands when
  `--db` is omitted, while preserving explicit user-provided database paths.

### Changed

- Commands now use the configured tenant when `--tenant` is omitted, while
  explicit CLI values and existing storage tenants retain precedence.
- `get_settings()` now inspects and validates settings without filesystem
  mutation; standalone initialization is available through
  `initialize_settings()`.

### Deprecated

### Removed

- Removed direct Pydantic and pydantic-settings dependencies in favor of
  python-dotenv and msgspec-based settings validation.
- Removed unused runtime dependencies and the unused msgspec YAML extra.

### Fixed

- File-store rollback and retained-release sync now reject corrupted assets
  before making the release current, and new sync releases verify reused data
  and schema assets before publication.

### Security

## [v0.6.0](https://github.com/DonalChilde/pfmsoft-eve-sd/compare/v0.5.0...v0.6.0) 2026-12-07

### Whats Changed in v0.6.0

Introduced a file-backed store, offline sync, and model generation.

### Added

- Added a file-backed store for tenant-bound release snapshots, with CLI and
  Python APIs for synchronization, inspection, rollback, and verification.
- Added model and converter generation from stored schemas, with optional
  exercising against stored records.
- Added seeded database creation and offline sync from complete downloaded
  releases for both storage backends.

### Changed

- Aligned database and file-store lifecycle and synchronization commands.

### Deprecated

### Removed

- Removed `db import`; use `db sync --from` for offline synchronization.

### Fixed

### Security

## 0.0.0 - 2025-11-09

### Whats Changed in 0.0.0

This is the start of something....

### Added

- Project Start

<https://keepachangelog.com/en/1.1.0/>

<!-- changelog-end -->
