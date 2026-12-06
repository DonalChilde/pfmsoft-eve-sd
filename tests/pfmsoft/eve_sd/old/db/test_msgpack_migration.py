"""Database serialization migration tests."""

import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from pfmsoft.eve_sd.old.cli.db.create import app
from pfmsoft.eve_sd.old.db.load_datasets import (
    write_db_metadata,
    write_sde_records_to_db,
)
from pfmsoft.eve_sd.old.db.models import (
    DatasetRecordIntMsgpack,
    DatasetRecordStrMsgpack,
    SerializationFormat,
)
from pfmsoft.eve_sd.old.db.query import DatasetDbQuery
from pfmsoft.eve_sd.old.helpers.sde_metadata import SdeMetadata, SdeVariant, SourceMedia


@pytest.mark.parametrize(
    ("model", "key"),
    [(DatasetRecordIntMsgpack, 1), (DatasetRecordStrMsgpack, "first")],
)
def test_msgpack_preserves_nested_keys(
    model: type[DatasetRecordIntMsgpack] | type[DatasetRecordStrMsgpack],
    key: Any,
) -> None:
    """MessagePack preserves integer and string keys within records."""
    data = {"nested": {1: "int", "1": "string"}, "unicode": "café"}
    assert model.from_record("test", (key, data)).deserialize_record() == data


def test_msgpack_preserves_yaml_list_records() -> None:
    """Some YAML datasets contain list-valued records instead of mappings."""
    data = [{"materialID": 3, "slotID": 1}]
    record = DatasetRecordIntMsgpack.from_record("slots", (500001, data))
    assert record.deserialize_record() == data


@pytest.mark.parametrize("value", [date(2020, 1, 1), {1, 2}, (1, 2)])
def test_msgpack_rejects_lossy_values(value: object) -> None:
    """Unsupported values fail rather than silently changing type."""
    with pytest.raises(TypeError, match="Unsupported MessagePack"):
        DatasetRecordIntMsgpack.serialize_record({"nested": value})


@pytest.mark.parametrize("legacy_format", ["yaml", "pickle"])
def test_legacy_database_format_requires_rebuild(
    rw_connection: sqlite3.Connection, legacy_format: str
) -> None:
    """Unsupported legacy formats fail without attempting deserialization."""
    rw_connection.execute(
        "INSERT INTO DatabaseSettings (row_id, serialization_format) VALUES (1, ?)",
        (legacy_format,),
    )
    query = DatasetDbQuery(rw_connection)
    with pytest.raises(ValueError, match="rebuild"):
        _ = query.serialization_format
    with pytest.raises(ValueError, match="rebuild"):
        _ = query.dataset_key_types


def test_yaml_source_rejects_json_before_database_creation(tmp_path: Path) -> None:
    """A lossy YAML/JSON import fails before the target DB is created."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "_sde.yaml").write_text(
        "sde:\n  buildNumber: 1\n  releaseDate: '2025-01-01'\n",
        encoding="utf-8",
    )
    target = tmp_path / "target"
    result = CliRunner().invoke(
        app,
        ["--from", str(source), "--to", str(target), "--serialization-format", "json"],
    )
    assert result.exit_code != 0
    assert not list(target.glob("*.db"))


def test_overwrite_rejects_legacy_database(tmp_path: Path) -> None:
    """An old database cannot be relabeled while its old payloads remain."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "_sde.yaml").write_text(
        "sde:\n  buildNumber: 1\n  releaseDate: '2025-01-01'\n",
        encoding="utf-8",
    )
    target = tmp_path / "target"
    target.mkdir()
    db_path = target / "test.db"
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "CREATE TABLE DatabaseSettings (row_id INTEGER, serialization_format TEXT)"
        )
        connection.execute("INSERT INTO DatabaseSettings VALUES (1, 'pickle')")
    result = CliRunner().invoke(
        app,
        ["--from", str(source), "--to", str(target), "--file-name", "test.db", "-o"],
    )
    assert result.exit_code != 0
    with sqlite3.connect(db_path) as connection:
        assert (
            connection.execute(
                "SELECT serialization_format FROM DatabaseSettings"
            ).fetchone()[0]
            == "pickle"
        )


def test_programmatic_yaml_json_write_is_rejected(
    rw_connection: sqlite3.Connection,
) -> None:
    """The programmatic write path rejects YAML/JSON without recording metadata."""
    with pytest.raises(ValueError, match="yaml"):
        write_sde_records_to_db(
            rw_connection,
            records=iter([(1, {"nested": {1: "value"}})]),
            key_type="int",
            dataset_name="sample",
            serialization_format=SerializationFormat.JSON,
            source_variant=SdeVariant.YAML,
        )
    assert (
        rw_connection.execute("SELECT COUNT(*) FROM DatasetKeyType").fetchone()[0] == 0
    )


def test_programmatic_write_rejects_conflicting_database_format(
    rw_connection: sqlite3.Connection,
) -> None:
    """Records cannot be written with a codec different from the database setting."""
    write_db_metadata(
        rw_connection,
        sde_metadata=SdeMetadata(
            buildNumber=1,
            releaseDate="2025-01-01",
            variant=SdeVariant.JSONL,
            source_media=SourceMedia.JSONL,
        ),
        serialization_format=SerializationFormat.MSGPACK,
    )
    with pytest.raises(ValueError, match="serialization format"):
        write_sde_records_to_db(
            rw_connection,
            records=iter([(1, {"_key": 1})]),
            key_type="int",
            dataset_name="sample",
            serialization_format=SerializationFormat.JSON,
            source_variant=SdeVariant.JSONL,
        )
    assert (
        rw_connection.execute("SELECT COUNT(*) FROM DatasetKeyType").fetchone()[0] == 0
    )


def test_metadata_cannot_relabel_existing_format(
    rw_connection: sqlite3.Connection,
) -> None:
    """Existing record bytes must not be relabeled with another format."""
    metadata = SdeMetadata(
        buildNumber=1,
        releaseDate="2025-01-01",
        variant=SdeVariant.JSONL,
        source_media=SourceMedia.JSONL,
    )
    write_db_metadata(
        rw_connection,
        sde_metadata=metadata,
        serialization_format=SerializationFormat.JSON,
    )
    with pytest.raises(ValueError, match="serialization format"):
        write_db_metadata(
            rw_connection,
            sde_metadata=metadata,
            serialization_format=SerializationFormat.MSGPACK,
        )
    assert (
        DatasetDbQuery(rw_connection).serialization_format == SerializationFormat.JSON
    )


def test_legacy_yaml_source_json_database_remains_readable(tmp_path: Path) -> None:
    """Old JSON databases remain readable even when originally sourced from YAML."""
    source = tmp_path / "source"
    source.mkdir()
    (source / "_sde.jsonl").write_text(
        '{"_key":"sde","buildNumber":1,"releaseDate":"2025-01-01"}\n',
        encoding="utf-8",
    )
    (source / "sample.jsonl").write_text('{"_key":1}\n', encoding="utf-8")
    target = tmp_path / "target"
    result = CliRunner().invoke(
        app, ["--from", str(source), "--to", str(target), "--file-name", "test.db"]
    )
    assert result.exit_code == 0, (result.output, result.exception)
    with sqlite3.connect(target / "test.db") as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("UPDATE SdeMetadata SET source_format = 'yaml'")
        query = DatasetDbQuery(connection)
        assert query.sde_metadata.variant == SdeVariant.YAML
        assert list(query.get_int_records("sample")) == [(1, {"_key": 1})]


@pytest.mark.parametrize(
    ("source_format", "requested", "expected"),
    [
        ("yaml", None, "msgpack"),
        ("jsonl", None, "json"),
        ("jsonl", "msgpack", "msgpack"),
    ],
)
def test_cli_create_and_query_round_trip(
    tmp_path: Path, source_format: str, requested: str | None, expected: str
) -> None:
    """Database creation and paginated queries honor the source/format policy."""
    source = tmp_path / "source"
    source.mkdir()
    if source_format == "yaml":
        (source / "_sde.yaml").write_text(
            "sde:\n  buildNumber: 1\n  releaseDate: '2025-01-01'\n",
            encoding="utf-8",
        )
        (source / "sample.yaml").write_text(
            "1:\n  nested: {2: value}\n2:\n  - materialID: 3\n",
            encoding="utf-8",
        )
        expected_record = {"nested": {2: "value"}}
    else:
        (source / "_sde.jsonl").write_text(
            '{"_key":"sde","buildNumber":1,"releaseDate":"2025-01-01"}\n',
            encoding="utf-8",
        )
        (source / "sample.jsonl").write_text(
            '{"_key":1,"nested":{"2":"value"}}\n', encoding="utf-8"
        )
        expected_record = {"_key": 1, "nested": {"2": "value"}}
    target = tmp_path / "target"
    args = ["--from", str(source), "--to", str(target), "--file-name", "test.db"]
    if requested is not None:
        args += ["--serialization-format", requested]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, (result.output, result.exception)
    with sqlite3.connect(target / "test.db") as connection:
        connection.row_factory = sqlite3.Row
        query = DatasetDbQuery(connection)
        assert query.serialization_format.value == expected
        records = dict(query.get_int_records("sample"))
        assert records[1] == expected_record
        if source_format == "yaml":
            assert records[2] == [{"materialID": 3}]
        assert list(query.get_int_records_page("sample", limit=1, offset=0)) == [
            (1, expected_record)
        ]
        metadata_records = list(query.get_str_records_page("_sde", limit=1, offset=0))
        assert metadata_records[0][0] == "sde"
        assert metadata_records[0][1]["buildNumber"] == 1
