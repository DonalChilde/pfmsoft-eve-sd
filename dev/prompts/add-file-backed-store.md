# Add a file-backed dataset store with incremental updates

## Status and goal

Planning; no implementation has started.

Add a directory-backed alternative for workloads that read whole datasets. It
should retain upstream JSONL and schema assets instead of parsing all records
into SQLite, while making each release a complete, stable snapshot. An
incremental sync downloads only changed or missing assets and publishes a new
release without exposing a partial snapshot.

Keep the existing SQLite database as-is. The file store is a separate backend
with its own class and on-disk format; do not make this a database migration or
an automatic replacement for `SdeDatabase`.

## Existing behavior to build on

- `SdeClient.download_release()` writes a complete release directory containing
  `<release-id>-manifest.json`, `data/*.jsonl`, and
  `schemas/*.schema.json`. It stages the download and publishes the directory
  by rename.
- `SdeClient.sync()`'s database path fetches the latest manifest, downloads all
  schemas, and downloads JSONL only for dataset/version pairs not already in
  SQLite. The database importer validates the complete snapshot before
  publishing it.
- Release manifests are parsed by `parse_release_manifest()` into
  `ReleaseManifest` and `DatasetManifest`. The raw manifest is retained, and
  schema parsing currently extracts database-index declarations as well as
  preserving the raw schema.
- SQLite queries support indexed single-record lookup, counts, publication
  filtering, and paging. The file store's primary use case is whole-dataset
  access, so those query guarantees are not assumed for the new backend.

## Proposed first-version scope

Provide a tenant-bound `SdeFileStore` that can:

- Create and open a store, recording and checking its tenant and format version.
- Initialize a store through a dedicated create command using exactly one
  source: `--download` to fetch the latest release, or a path to an already
  downloaded complete release. Prefer `--from PATH` for the local path option,
  consistent with `eve-sd db import --from`.
- Import a complete downloaded release directory.
- Sync to the remote latest release, reusing unchanged dataset and schema
  files from prior releases.
- Report the current release and list retained releases and datasets.
- Return the parsed release manifest and schema, and iterate dataset records
  lazily as decoded JSON objects. Allow callers to supply a converter and
  iterate converted objects without first materializing the dataset.
- Verify digests for a selected dataset or all retained assets on request.
- Generate model packages and exercise the generated formats directly against
  a selected file-store release.
- Roll back by atomically changing the current-release pointer to an already
  retained release.

Keep releases immutable after publication. Retain all published releases in
the initial implementation; do not add range retention or automatic garbage
collection. To reclaim space, users can create a fresh store and sync/import
the desired release.

Do not implement indexed record lookup, record counts, publication filtering,
offset paging, general JSON Schema validation, or compatibility adapters that
make `SdeFileStore` masquerade as `SdeDatabase`. Do not change SQLite schema,
transactions, existing database CLI behavior, or existing database public
imports. Reuse shared parsing and client functionality; extract common storage
abstractions only if the second implementation demonstrates a concrete need.

### Create command source modes

The create command creates the store and seeds its first current release in one
operation. Require exactly one of these sources:

```text
eve-sd store create --store ./data/sde-store --tenant tranquility --download
eve-sd store create --store ./data/sde-store --tenant tranquility \
    --from ./downloads/RELEASE_ID
```

`--download` fetches the latest complete release for the selected tenant using
`SdeClient`; `--from PATH` imports a complete release already on disk without
network access. Reject both options together and reject neither option.
Use existing CLI error/reporting conventions and machine-readable success
output. The local release directory does not prove which tenant it came from:
the selected tenant is an association supplied by the caller, not a verified
property of that download.

Do not expose a successfully initialized but empty store if downloading,
validation, or initial publication fails. Stage the initial store and release
under the destination's parent, then publish the completed store only after
the release and current pointer are valid. If the destination already exists,
fail without modifying it. Clean up only the command's own temporary staging
directory on failure.

## Proposed on-disk format

```text
<store>/
    store.json                    # format version and tenant
    current.json                  # current release ID; atomically replaced
    releases/
        <release-id>/
            <release-id>-manifest.json
            store-manifest.json   # dataset/schema metadata and asset paths
            data/                 # assets introduced by this release
            schemas/              # schemas introduced by this release
    .staging/                     # incomplete imports/syncs; never published
```

The per-release store manifest is the complete view of that release, not just
the assets physically added in that directory. For each dataset it records at
least the upstream data version and a path to the JSONL asset and schema asset.
Paths may reference files in earlier release directories, allowing unchanged
assets to be reused without copying. Paths are relative to the store root,
normalized, and must resolve inside it. The upstream release manifest remains
the source of release metadata and asset URLs; do not duplicate or rewrite it.

Record a SHA-256 digest and byte size for each stored asset in the store
manifest. Compute these while importing/downloading, before publication.
Opening a store validates metadata and the current pointer without reading
every potentially large JSONL file. Missing referenced files must be reported
clearly and must not be treated as an empty dataset.

### Digest verification options

The digest detects truncation, accidental changes, and incorrect reuse; it is
not an authenticity signature. The expected digest is stored in the local
manifest, so it does not prove that the original download came from a trusted
publisher.

| Strategy | Benefit | Cost / limitation |
| --- | --- | --- |
| Verify only on import/download | No extra read of unchanged files during normal access; each newly stored asset is checked before publication. | Later disk corruption or manual edits are not detected until another verification path reads the digest. |
| Pre-verify an asset before iteration | No record is yielded from a corrupt file; the iterator can then read the file normally. | Requires a full extra pass over that dataset before the actual read, increasing latency and I/O. |
| Hash while yielding records | One sequential pass; corruption is detected at end-of-file without a pre-scan. | The mismatch is raised only after earlier records may already have been yielded. A partially consumed iterator cannot claim the digest was verified. |
| Explicit store verification | Lets users check all or selected retained assets before relying on them, without slowing every open. | Reads every selected asset in full and can be expensive for a large store; a later external modification is still possible. |

Recommended first version: compute and record each asset's digest and size once
when it is downloaded or imported. Do not re-hash on store open, during normal
record iteration, or for unchanged assets during sync. Provide an explicit
on-demand `verify()` operation for one dataset or all assets in a selected
release/store; it streams each selected file once and compares the result with
the recorded digest and size. This keeps the common read path simple and avoids
extra I/O, at the cost of detecting later corruption only when verification is
requested (or when ordinary parsing encounters malformed content). Treat this
as accidental-corruption detection, not authenticity or protection against a
local actor who can modify both data and manifest.

The root `current.json` is the sole active-release pointer. Its replacement
must be atomic so readers see either the previous complete release or the new
complete release. Release directories and referenced assets are written to a
private staging location, validated, then published before the pointer changes.
An error before pointer replacement leaves the old current release usable.
Document the initial implementation as single-writer; concurrent mutation of
one store is unsupported unless an existing portable locking approach is
identified.

Validate release IDs and dataset names before using them as path components.
Treat all paths read from store metadata as untrusted: reject absolute paths,
parent traversal, and symlinks that resolve outside the store.

## Import and sync behavior

### Complete import

1. Parse and validate the upstream release manifest with existing metadata
   parsers; require the directory name to match its release ID.
2. Require every manifest dataset's JSONL and schema asset.
3. Validate each schema with the shared parser, and hash/size each asset while
   reading it. Do not parse every record or impose SQLite key/index constraints.
4. Build the complete per-release store manifest in staging.
5. Publish the release directory atomically. For the first release, set the
   current pointer only after publication succeeds.

Importing a release already present must not overwrite immutable files. Reject
conflicting content/metadata or define and test verified idempotence; decide
which behavior is appropriate before implementation.

### Incremental sync

1. Ensure client and store tenants match; fetch and parse latest manifest.
2. Compare the latest release with the current release. For each dataset,
   reuse its JSONL when the upstream data version is unchanged and the
   referenced asset is present; download it otherwise. Always obtain the
   latest schema (matching the existing SQLite sync contract), and reuse the
   previous schema path when its bytes are identical.
3. A schema-only change creates a new release manifest entry pointing at the
   new schema and reusing the existing JSONL. It is not blocked by SQLite's
   schema/index compatibility rules.
4. Stage all new assets and a complete store manifest. Validate paths and
   recorded hashes/sizes for newly downloaded assets, plus metadata consistency
   and required asset coverage. Check that reused paths still exist, but do
   not re-hash every unchanged large JSONL file on every sync.
5. Publish the immutable release directory, then atomically replace
   `current.json`. If downloading, validation, or publication fails, preserve
   the previous pointer and clean up temporary staging data.

If latest is already current, treat sync as a verified no-op or document the
smallest safe metadata refresh. If a release ID already exists but differs from
the staged release, fail without overwriting it. Do not silently roll the
current pointer backward when the remote latest is older.

## API, record iteration, and ownership boundaries

Place the implementation in a separate `file_store` package (or module if the
resulting implementation remains small); keep shared result types in the
existing root `models.py` only when they genuinely apply to both backends.
The store should own its root path and validated metadata, but it does not
keep a database connection open.

Use explicit create/open operations, mirroring the clarity of `SdeDatabase`.
The record API returns iterators, never lists by default:

```python
with SdeFileStore.open(Path("./data/sde-store"), tenant="tranquility") as store:
    manifest = store.get_release()
    schema = store.get_schema("types")
    records = store.iter_records("types")
    converted = store.iter_records("types", converter=converters.types)
```

`iter_records()` yields one `dict[str, object]` per JSONL line. Its optional
converter is a callable from that decoded object to a caller-selected object
type; generated model converters are one intended use. Use overloads or
equivalent typing so omitting the converter yields dictionaries and supplying
one yields the converter's result type. Open the file lazily and close it when
the iterator is exhausted or closed. Decode one JSON object at a time,
preserving source order and keeping memory bounded; report malformed JSON,
non-object records, I/O errors, and converter failures with dataset and
line/path context. Digest verification is an explicit store operation, not
part of ordinary record iteration. Do not catch read/conversion errors and
return a short or empty successful result.

Model generation should reuse the existing schema parser, renderers, output
formats, and conversion helpers. It needs release metadata, dataset names, and
schemas, but should not require database-only indexed record counts.
Exercising must read the selected release through file-store iterators and
compare raw dictionaries with converted objects without materializing an
entire dataset in memory. Refactor the exercise worker's source description so
it can reopen either a database or file store read-only; do not make
`SdeFileStore` masquerade as `SdeDatabase`. Migrate exercise reports for both
backends to one version-2 schema; keep backend-specific measurements explicit
and do not claim SQLite-specific measurements for file-store runs.

### Exercise report schema (selected)

Continue writing `model-exercise.json`, but use schema version 2 for both
SQLite and file-store exercise runs. Replace the version-1 `database` path and
top-level `sqlite` field with a discriminated `source` object:

```json
{
  "schema_version": 2,
  "source": {
    "kind": "file_store",
    "path": "/data/sde-store",
    "format_version": 1,
    "asset_hashes": {"types": "sha256:..."}
  }
}
```

For SQLite, use `"kind": "sqlite"`, the database path, and the database format
version, plus its SQLite runtime version. The file-store variant has its store
format version and the hashes of datasets included in the exercise. Model these
as a discriminated union; do not emit null or fabricated backend-specific
values. Keep common fields for tenant, release/build/date, datasets, schema
hashes, formats, repeats, generation time, Python/platform/msgspec versions,
method, success, trials, failures, and summaries. Database reports need not
calculate new record hashes.

The `method` field must accurately describe the source-specific read and
conversion timings. Keep the existing `model-exercise.json` name and report
path API. Update the report model, worker request/response decoding, docs, and
tests to schema version 2 for both backends. Since the app is in active
development, do not add a compatibility layer for version-1 reports or keep
duplicate report formats. Document that database and file-store timings use
different read paths and are not directly comparable. Reserve later schema
version bumps for incompatible changes.

Keep `SdeFileStore` out of the root package API until a stable public surface is
agreed; export it from its owning package with an explicit `__all__`. Keep its
commands in a distinct CLI group; do not silently redirect existing `db`
commands or imply that indexed database queries are available.

## Implementation sequence

1. **Confirm format and API decisions**
   - Decide whether duplicate imports are verified no-ops or errors.
   - Decide whether `SdeFileStore` itself needs context-manager support; each
     record iterator must own and close its file handle independently.
2. **Implement format and safe path handling**
   - Define typed internal models and strict parsing for `store.json`,
     `current.json`, and each `store-manifest.json`.
   - Validate format version, tenant, IDs, manifest agreement, relative paths,
     file existence, sizes, and hashes through focused helpers.
3. **Implement create/open and complete import**
   - Use private staging and atomic publication.
   - Add regression coverage for malformed metadata, incomplete releases,
     path traversal/symlink escapes, duplicate release IDs, and failures that
     must leave the current release unchanged.
4. **Implement sync, record iterators, and rollback**
   - Reuse the existing client and metadata parser; avoid duplicating download
     retry/concurrency behavior.
   - Test raw and converted iteration, line-specific decode/conversion errors,
     early iterator close, explicit on-demand digest verification, and bounded
     memory behavior.
   - Test unchanged data reuse, changed data download, schema-only changes,
     missing referenced files, tenant mismatch, no-op/older releases, and
     rollback pointer atomicity.
5. **Support model generation and exercising**
   - Reuse existing schema parsing/rendering for the file store.
   - Exercise generated formats through record iterators; verify full-dataset
     equality while streaming and account for source identity in worker
     requests and reports.
   - Migrate both backends to report schema version 2; test the tagged source
     fields, backend-specific metadata, and source-specific timing method.
     Preserve SQLite generation and measurement behavior apart from the
     intentional report-schema change.
6. **Add the create command and document**
   - Add a dedicated store command group without changing `db init` or other
     database commands.
   - Test both source modes, mutually exclusive/required source validation,
     tenant handling, destination conflicts, and cleanup when download or
     import fails.
   - Document the online and offline create forms, including that a local
     release directory cannot establish its originating tenant.
7. **Validate**
   - Add focused user/API documentation for layout, behavior, limitations, and
     recovery from corruption.
   - Run the focused file-store tests, related client/metadata tests, Ruff,
     formatting, and Pylance checks.
   - Exercise a small fixture containing multiple releases and a real-sized
     dataset read without requiring a live network call.

## Validation and completion criteria

- A fresh store can be created, opened, and bound to the expected tenant.
- Complete import and sync produce immutable, complete release snapshots;
  failed operations never change the current pointer.
- Unchanged dataset files are reused by reference; changed or missing files
  are downloaded and validated before publication.
- Schema-only updates are represented correctly without rewriting dataset
  bytes.
- Current/historical manifest, schema, dataset access, release listing, and
  rollback use the selected snapshot consistently.
- Record iteration is lazy, ordered, and bounded in memory; optional conversion
  yields converted objects while preserving explicit parse, conversion, and
  I/O errors. Digest mismatches are reported by on-demand verification.
- Model generation and exercising work against file-store releases without
  database-only record indexes or full-dataset materialization.
- Both backends produce `model-exercise.json` with the same version-2 report
  shape and a correctly tagged source descriptor; SQLite-only metadata appears
  only for SQLite runs.
- Corrupt, missing, malformed, or escaping assets produce explicit errors when
  encountered during reads or on-demand verification, never empty-data or
  success-shaped fallbacks.
- Existing SQLite storage behavior, schema, and public API remain unchanged;
  the exercise-report schema change is intentional.
- Tests use local fixtures and mocked external dependencies; live sync is not
  acceptance testing.
