"""Database record model classes and serialization helpers.

Records are stored in SQLite as bytes. Concrete model classes combine key type
(``str`` or ``int``) and serialization format (JSON or MessagePack) so load
and save paths can choose the correct conversion behavior. In table storage,
``record_key`` and ``dataset_name`` map to columns used for logical identity,
while ``row_id`` remains the SQLite primary key.

Example:
    record = {"_key": "example_key", "field1": "value1", "field2": 42}
    dataset_record = DatasetRecordStrMsgpack(
        record_key=record["_key"],
        dataset_name="example_dataset",
        record=DatasetRecordStrMsgpack.serialize_record(record),
    )
    assert dataset_record.deserialize_record() == record
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol, Self

import msgspec
from pfmsoft.eve_snippets import json_io

from pfmsoft.eve_sd.old.protocols import IntKeyedRecord, Record, StrKeyedRecord


class SerializationFormat(StrEnum):
    """Supported on-disk serialization formats for stored record bytes."""

    JSON = "json"
    MSGPACK = "msgpack"


@dataclass(slots=True, kw_only=True)
class DatasetRecordBase:
    """Base dataclass for one serialized dataset record.

    Attributes:
        record_key: Record identifier value from the source dataset.
        dataset_name: Dataset name this record belongs to.
        record: Serialized record payload as raw bytes.
    """

    record_key: Any
    dataset_name: str
    record: bytes

    @staticmethod
    def serialize_record(record: Record) -> bytes:
        """Serialize a typed record mapping into raw bytes.

        Args:
            record: Record mapping to serialize.

        Returns:
            Byte representation of the input record.
        """
        raise NotImplementedError(
            "This method should be implemented in subclasses to serialize the record."
        )

    def deserialize_record(self) -> Record:
        """Deserialize this instance's raw record bytes into a Python value.

        Returns:
            Deserialized record payload.
        """
        raise NotImplementedError(
            "This method should be implemented in subclasses to deserialize the record bytes."
        )


class SerializerProtocol(Protocol):
    """Protocol for serializer behavior used by concrete record classes."""

    @staticmethod
    def serialize_record(record: Record) -> bytes:
        """Serialize a record to bytes."""
        raise NotImplementedError(
            "This method should be implemented in subclasses to serialize the record."
        )

    def deserialize_record(self) -> Record:
        """Deserialize record bytes into a typed record mapping."""
        raise NotImplementedError(
            "This method should be implemented in subclasses to deserialize the record bytes."
        )


@dataclass(slots=True, kw_only=True)
class DatasetRecordStrBase(DatasetRecordBase):
    """Base model for rows where the ``record_key`` column is text."""

    record_key: str

    @classmethod
    def from_record(cls, dataset_name: str, keyed_record: StrKeyedRecord) -> Self:
        """Create a string-keyed model instance from an in-memory record.

        Args:
            dataset_name: Dataset/table name for storage.
            keyed_record: ``(record_key, record)`` tuple.

        Returns:
            New model instance with serialized ``record`` bytes.
        """
        record_key, record = keyed_record
        return cls(
            record_key=record_key,
            dataset_name=dataset_name,
            record=cls.serialize_record(record),
        )


@dataclass(slots=True, kw_only=True)
class DatasetRecordIntBase(DatasetRecordBase):
    """Base model for rows where the ``record_key`` column is integer."""

    record_key: int

    @classmethod
    def from_record(cls, dataset_name: str, keyed_record: IntKeyedRecord) -> Self:
        """Create an integer-keyed model instance from an in-memory record.

        Args:
            dataset_name: Dataset/table name for storage.
            keyed_record: ``(record_key, record)`` tuple.

        Returns:
            New model instance with serialized ``record`` bytes.
        """
        record_key, record = keyed_record
        return cls(
            record_key=record_key,
            dataset_name=dataset_name,
            record=cls.serialize_record(record),
        )


@dataclass(slots=True, kw_only=True)
class DatasetRecordStrJson(DatasetRecordStrBase):
    """String-keyed record model using JSON serialization."""

    def deserialize_record(self) -> Record:
        """Deserialize JSON bytes into a record mapping."""
        record = json_io.json_loads(self.record)
        return record

    @staticmethod
    def serialize_record(record: Record) -> bytes:
        """Serialize a record mapping to UTF-8 JSON bytes."""
        return json_io.json_dump_bytes(record)


@dataclass(slots=True, kw_only=True)
class DatasetRecordIntJson(DatasetRecordIntBase):
    """Integer-keyed record model using JSON serialization."""

    def deserialize_record(self) -> Record:
        """Deserialize JSON bytes into a record mapping."""
        record = json_io.json_loads(self.record)
        return record

    @staticmethod
    def serialize_record(record: Record) -> bytes:
        """Serialize a record mapping to UTF-8 JSON bytes."""
        return json_io.json_dump_bytes(record)


@dataclass(slots=True, kw_only=True)
class DatasetRecordStrMsgpack(DatasetRecordStrBase):
    """String-keyed record model using MessagePack serialization."""

    def deserialize_record(self) -> Record:
        """Deserialize MessagePack bytes into a record mapping."""
        return msgspec.msgpack.decode(self.record, type=Record)

    @staticmethod
    def serialize_record(record: Record) -> bytes:
        """Serialize a record mapping to MessagePack bytes."""
        return _encode_msgpack_record(record)


@dataclass(slots=True, kw_only=True)
class DatasetRecordIntMsgpack(DatasetRecordIntBase):
    """Integer-keyed record model using MessagePack serialization."""

    def deserialize_record(self) -> Record:
        """Deserialize MessagePack bytes into a record mapping."""
        return msgspec.msgpack.decode(self.record, type=Record)

    @staticmethod
    def serialize_record(record: Record) -> bytes:
        """Serialize a record mapping to MessagePack bytes."""
        return _encode_msgpack_record(record)


def _encode_msgpack_record(record: Record) -> bytes:
    if isinstance(record, dict) and any(type(key) not in (str, int) for key in record):
        raise TypeError("MessagePack record keys must be strings or integers.")
    _validate_msgpack_value(record)
    return msgspec.msgpack.encode(record)


def _validate_msgpack_value(value: object) -> None:
    """Reject values that would silently change type in an untyped round trip."""
    if type(value) in (str, int, float, bool, bytes, type(None)):
        return
    if type(value) is list:
        for item in value:
            _validate_msgpack_value(item)
        return
    if type(value) is dict:
        for key, item in value.items():
            _validate_msgpack_value(key)
            _validate_msgpack_value(item)
        return
    raise TypeError(
        f"Unsupported MessagePack record value type: {type(value).__name__}"
    )
