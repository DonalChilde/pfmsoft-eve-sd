# Troubleshooting

Check `eve-sd COMMAND --help` for options. Errors are written to stderr;
JSON output is on stdout. Check the [application directory and settings](operations.md#output-and-settings)
if a command appears to select the wrong database or tenant.

## Existing or missing target

`init` and `create` refuse to replace an existing database or store. Choose a
new path or open the intended existing target. Other database commands require
an initialized eve-sd database; they do not initialize an arbitrary SQLite
file. Seeded database creation requires hard-link support in the destination
filesystem. A complete download and a new file-store release require atomic
no-replace directory publication; unsupported filesystems report an error.

## Offline source or tenant mismatch

Offline sync requires a complete release directory with its manifest, every
declared JSONL file, and every schema, including files for reused versions.
The source directory does not identify its tenant: confirm its provenance
before importing it into a tenant-bound target. See
[download and sync](releases.md). A freshness comparison checks dataset
membership and upstream versions, not record contents or schemas.

## Older release or retention failure

Sync rejects a release older than the current one. Use an explicit rollback to
activate an earlier retained release. Before applying SQLite retention, stop
queries in all processes and review its preview; removed releases may not be
available upstream. If concurrent retention removes content that sync selected
for reuse, retry sync. See [release history](operations.md#manage-release-history).

## File-store verification or record read fails

Do not edit files in a store, including earlier release directories referenced
by later releases. Use `store verify` to check stored sizes and hashes.
Verification does not repair damage or authenticate its source: restore from a
known-good backup or create a fresh store. A malformed JSONL record can be
reported during iteration even if sync succeeded. Keep mutations single-writer.

## Model generation or exercise fails

Generation refuses existing generated files unless `--overwrite` is supplied.
Unsupported schema constructs or naming collisions stop generation before
writing; a filesystem error during writing can leave some files changed. An
exercise failure preserves generated packages and a diagnostic
`model-exercise.json` (`model-exercise-localized.json` for localized models)
when the report completes. Review it before retrying.
Unexpected worker failures may prevent a completed report. See
[model generation and exercise](models.md).

## Build the documentation

With the project's development dependencies already installed, from the
repository root:

```bash
uv run --no-sync zensical serve
uv run --no-sync zensical build --clean --strict
```

Preview is a local development server. The build writes to `site/`; `--clean`
clears the build cache. Inspect those paths and preserve any needed files before
building. If dependencies are missing, install them using the project's
approved workflow first. See the [contributor workflow](https://github.com/DonalChilde/pfmsoft-eve-sd/blob/main/dev/docs/workflow.md).
The repository's Pages workflow does not itself prove a deployment is live.
