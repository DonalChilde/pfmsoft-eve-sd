"""Tests for eve_sd.db.models serialization."""

from pfmsoft.eve_sd.old.db.models import (
    DatasetRecordIntJson,
    DatasetRecordIntMsgpack,
    DatasetRecordStrJson,
    DatasetRecordStrMsgpack,
)

SAMPLE_INT_RECORD: dict = {"_key": 42, "name": "Stargate", "active": True}
SAMPLE_STR_RECORD: dict = {"_key": "alpha", "name": "Alpha Corp", "count": 7}


class TestDatasetRecordStrJson:
    """Tests for DatasetRecordStrJson serialization."""

    def test_serialize_produces_bytes(self) -> None:
        """serialize_record returns bytes."""
        result = DatasetRecordStrJson.serialize_record(SAMPLE_STR_RECORD)
        assert isinstance(result, bytes)

    def test_round_trip_via_from_record(self) -> None:
        """from_record → deserialize_record preserves the original record."""
        instance = DatasetRecordStrJson.from_record(
            "test_dataset", ("alpha", SAMPLE_STR_RECORD)
        )
        assert instance.deserialize_record() == SAMPLE_STR_RECORD


class TestDatasetRecordIntJson:
    """Tests for DatasetRecordIntJson serialization."""

    def test_round_trip_via_from_record(self) -> None:
        """from_record → deserialize_record preserves the original record."""
        instance = DatasetRecordIntJson.from_record(
            "test_dataset", (42, SAMPLE_INT_RECORD)
        )
        assert instance.deserialize_record() == SAMPLE_INT_RECORD


class TestDatasetRecordStrMsgpack:
    """Tests for DatasetRecordStrMsgpack serialization."""

    def test_serialize_produces_bytes(self) -> None:
        """serialize_record returns bytes."""
        result = DatasetRecordStrMsgpack.serialize_record(SAMPLE_STR_RECORD)
        assert isinstance(result, bytes)

    def test_round_trip_via_from_record(self) -> None:
        """from_record → deserialize_record preserves the original record."""
        instance = DatasetRecordStrMsgpack.from_record(
            "test_dataset", ("alpha", SAMPLE_STR_RECORD)
        )
        assert instance.deserialize_record() == SAMPLE_STR_RECORD


class TestDatasetRecordIntMsgpack:
    """Tests for DatasetRecordIntMsgpack serialization."""

    def test_round_trip_via_from_record(self) -> None:
        """from_record → deserialize_record preserves the original record."""
        instance = DatasetRecordIntMsgpack.from_record(
            "test_dataset", (42, SAMPLE_INT_RECORD)
        )
        assert instance.deserialize_record() == SAMPLE_INT_RECORD


class TestSerializationFormatsDiffer:
    """Verify that JSON and MessagePack produce distinct byte payloads."""

    def test_str_formats_produce_different_bytes(self) -> None:
        """The string-keyed serializers emit different byte sequences."""
        json_bytes = DatasetRecordStrJson.serialize_record(SAMPLE_STR_RECORD)
        msgpack_bytes = DatasetRecordStrMsgpack.serialize_record(SAMPLE_STR_RECORD)
        assert json_bytes != msgpack_bytes

    def test_int_formats_produce_different_bytes(self) -> None:
        """The integer-keyed serializers emit different byte sequences."""
        json_bytes = DatasetRecordIntJson.serialize_record(SAMPLE_INT_RECORD)
        msgpack_bytes = DatasetRecordIntMsgpack.serialize_record(SAMPLE_INT_RECORD)
        assert json_bytes != msgpack_bytes
