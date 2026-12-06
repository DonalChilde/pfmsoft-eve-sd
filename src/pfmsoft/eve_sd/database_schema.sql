-- Version 1 stores release snapshots separately from reusable dataset content.
-- One database is bound to one tenant; database_settings is its singleton.
CREATE TABLE releases (
    release_id    TEXT PRIMARY KEY,
    build_number  INTEGER NOT NULL,
    release_date  TEXT NOT NULL,
    manifest_json BLOB NOT NULL,
    manifest_hash TEXT NOT NULL
) STRICT;

CREATE TABLE database_settings (
    singleton          INTEGER PRIMARY KEY CHECK (singleton = 1),
    tenant             TEXT NOT NULL,
    current_release_id TEXT REFERENCES releases(release_id)
) STRICT;

CREATE TABLE dataset_content (
    content_id    INTEGER PRIMARY KEY,
    dataset_name  TEXT NOT NULL,
    data_version  TEXT NOT NULL,
    key_field     TEXT NOT NULL,
    key_type      TEXT NOT NULL CHECK (key_type IN ('integer', 'string')),
    record_count  INTEGER NOT NULL CHECK (record_count >= 0),
    content_hash  TEXT NOT NULL,
    UNIQUE (dataset_name, data_version),
    UNIQUE (content_id, dataset_name),
    UNIQUE (content_id, key_type)
) STRICT;

-- A release points to dataset content and a schema independently. This lets
-- releases reuse identical data while retaining schema-only changes.
CREATE TABLE schemas (
    schema_hash TEXT PRIMARY KEY,
    schema_json BLOB NOT NULL
) STRICT;

CREATE TABLE release_datasets (
    release_id   TEXT NOT NULL REFERENCES releases(release_id),
    dataset_name TEXT NOT NULL,
    content_id   INTEGER NOT NULL,
    schema_hash  TEXT NOT NULL REFERENCES schemas(schema_hash),
    PRIMARY KEY (release_id, dataset_name),
    FOREIGN KEY (content_id, dataset_name)
        REFERENCES dataset_content(content_id, dataset_name)
) STRICT, WITHOUT ROWID;

-- Integer and text keys use separate STRICT tables so SQLite preserves their
-- types and orders each key according to its declared schema type. A NULL
-- published value means the schema has no publication index for that dataset.
CREATE TABLE records_int (
    content_id  INTEGER NOT NULL,
    key_type    TEXT NOT NULL DEFAULT 'integer' CHECK (key_type = 'integer'),
    record_key  INTEGER NOT NULL,
    record_json BLOB NOT NULL,
    published   INTEGER CHECK (published IN (0, 1)),
    PRIMARY KEY (content_id, record_key),
    FOREIGN KEY (content_id, key_type)
        REFERENCES dataset_content(content_id, key_type)
) STRICT, WITHOUT ROWID;

CREATE TABLE records_str (
    content_id  INTEGER NOT NULL,
    key_type    TEXT NOT NULL DEFAULT 'string' CHECK (key_type = 'string'),
    record_key  TEXT NOT NULL,
    record_json BLOB NOT NULL,
    published   INTEGER CHECK (published IN (0, 1)),
    PRIMARY KEY (content_id, record_key),
    FOREIGN KEY (content_id, key_type)
        REFERENCES dataset_content(content_id, key_type)
) STRICT, WITHOUT ROWID;

CREATE INDEX records_int_published ON records_int (content_id, published);
CREATE INDEX records_str_published ON records_str (content_id, published);
-- These indexes support shared-content and shared-schema reference checks
-- during retention and garbage collection.
CREATE INDEX release_datasets_content ON release_datasets (content_id);
CREATE INDEX release_datasets_schema ON release_datasets (schema_hash);
