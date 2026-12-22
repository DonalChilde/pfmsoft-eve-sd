# Download and sync releases

To keep a complete download for offline sync into either backend, use fresh
destination paths:

```bash
eve-sd download --to ./downloads --release latest --tenant tranquility
# Substitute the release ID returned by download.
eve-sd db create --db ./data/sde.db --tenant tranquility \
  --from ./downloads/RELEASE_ID
eve-sd store create --store ./data/sde-store --tenant tranquility \
  --from ./downloads/RELEASE_ID
# Update existing targets from another complete release:
eve-sd db sync --db ./data/sde.db --from ./downloads/RELEASE_ID
eve-sd store sync --store ./data/sde-store --from ./downloads/RELEASE_ID
# Compare the downloaded manifest without modifying either target:
eve-sd db freshness --db ./data/sde.db --from ./downloads/RELEASE_ID
eve-sd store freshness --store ./data/sde-store --from ./downloads/RELEASE_ID
```

The download contains every dataset and schema:

```text
downloads/RELEASE_ID/
  RELEASE_ID-manifest.json
  data/DATASET.jsonl
  schemas/DATASET.schema.json
```

Offline sync requires every declared data and schema file, even for unchanged
versions. Freshness reads only the manifest and compares dataset membership
and versions, not schemas or records. Both offline operations make no network
requests. A downloaded directory does not identify its tenant, so ensure it
matches the target tenant; the CLI warns on stderr.

Freshness reports use `target_release_id`, `target_build_number`, and
per-dataset `target_version` for either a local or remote target.

Sync reuses unchanged dataset versions without checking their incoming record
contents. It rejects older releases; use `rollback` for an earlier retained
release. After rollback, sync can reactivate a newer retained release when its
manifest and schemas match.
