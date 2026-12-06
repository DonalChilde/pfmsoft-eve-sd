"""Database helpers for the eve_static_data package.

Eve Static Data offers a SQLite database for storing and accessing the SDE data.

This allows for accessing particular records without having to load the entire SDE dataset
into memory, which can be quite large.

Records are stored as JSON or MessagePack bytes in a single column without
requiring a separate schema for each dataset. Their integer or string record
keys are stored separately for indexing. YAML sources use MessagePack to retain
nested integer mapping keys; JSONL sources may use either format.
"""
