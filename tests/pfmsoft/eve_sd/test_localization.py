"""Tests for localized record retrieval."""

from pathlib import Path
from typing import cast

import pytest

from pfmsoft.eve_sd import (
    LocalizedLanguage,
    SdeDatabase,
    SdeFileStore,
)
from pfmsoft.eve_sd.errors import FileStoreIntegrityError, ReleaseIntegrityError
from pfmsoft.eve_sd.localization import prepare_localization
from tests.pfmsoft.eve_sd.database.test_queries import (
    _write_release,  # pyright: ignore[reportPrivateUsage]
)

LOCALIZED_SCHEMA: dict[str, object] = {
    "type": "object",
    "x-sde-key": "id",
    "properties": {
        "id": {"type": "integer"},
        "title": {"$ref": "#/$defs/Localized"},
        "subtitle": {"$ref": "#/$defs/Localized"},
        "nested": {"$ref": "#/$defs/Container"},
        "unrelated": {
            "type": "object",
            "properties": {"en": {"type": "string"}},
        },
    },
    "required": ["id", "title"],
    "$defs": {
        "Localized": {
            "type": "object",
            "properties": {
                language: {"type": "string"}
                for language in ("de", "en", "es", "fr", "ja", "ko", "ru", "zh")
            },
            "required": ["en"],
            "additionalProperties": False,
        },
        "LocalizedAlias": {"$ref": "#/$defs/Localized"},
        "Container": {
            "type": "object",
            "properties": {
                "labels": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/LocalizedAlias"},
                },
                "aliases": {
                    "type": "object",
                    "additionalProperties": {"$ref": "#/$defs/LocalizedAlias"},
                },
                "tooltip": {"$ref": "#/$defs/Localized"},
            },
        },
    },
}

LOCALIZED_RECORDS: list[dict[str, object]] = [
    {
        "id": 1,
        "title": {"de": "Titel", "en": "Title"},
        "nested": {
            "labels": [{"en": "Array label"}],
            "aliases": {"primary": {"de": "Alias", "en": "Alias"}},
        },
        "unrelated": {"en": "Keep this map"},
    },
    {
        "id": 2,
        "title": {"en": "English title"},
        "subtitle": {"ru": "Nur"},
    },
    {"id": 3, "title": {"fr": "Titre"}},
]


def _write_localized_release(
    root: Path,
    *,
    release_id: str = "r1",
    version: str = "types-v1",
    schema: dict[str, object] = LOCALIZED_SCHEMA,
) -> Path:
    """Write a small release with localized fields in several schema positions."""
    return _write_release(
        root,
        release_id=release_id,
        release_date=(
            "2026-12-01T11:07:01Z" if release_id == "r1" else "2026-12-02T11:07:01Z"
        ),
        tables={"types": (version, schema, LOCALIZED_RECORDS)},
    )


def test_database_localizes_records_and_preserves_optional_absence(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """All database reads localize by schema and leave absent fields absent."""
    release = _write_localized_release(tmp_path)
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(release)

        record = database.get_record("types", 1, localized=LocalizedLanguage.DE)
        assert record == {
            "id": 1,
            "title": "Titel",
            "nested": {
                "labels": ["Array label"],
                "aliases": {"primary": "Alias"},
            },
            "unrelated": {"en": "Keep this map"},
        }
        assert "subtitle" not in cast(dict[str, object], record)

        records = database.get_records("types", localized="de")
        assert records == [
            (1, record),
            (2, {"id": 2, "title": "English title", "subtitle": None}),
            (3, {"id": 3, "title": "NotAvailable"}),
        ]
        assert database.get_paged_records(
            "types", localized="en", limit=1, offset=1
        ) == [(2, {"id": 2, "title": "English title", "subtitle": None})]

        converted: list[dict[str, object]] = []

        def converter(value: dict[str, object]) -> dict[str, object]:
            converted.append(value)
            return value

        assert (
            database.get_record("types", 1, localized="de", converter=converter)
            == record
        )
        assert converted == [record]
        assert caplog.records
        assert "dataset 'types'" in caplog.text
        assert "record 2" in caplog.text
        assert "$.subtitle" in caplog.text
        assert "language 'de'" in caplog.text


@pytest.mark.parametrize(
    ("record_id", "title", "field_path"),
    [
        (1, None, "$.title"),
        (2, {"de": 5, "en": "English"}, "$.title"),
        (3, {"fr": "French", "en": 5}, "$.title"),
    ],
)
def test_database_rejects_invalid_values_used_by_localization(
    tmp_path: Path,
    record_id: int,
    title: object,
    field_path: str,
) -> None:
    """Invalid values at localized paths raise a contextual integrity error."""
    records: list[dict[str, object]] = [{"id": record_id, "title": title}]
    release = _write_release(
        tmp_path,
        release_id="bad",
        release_date="2026-12-01T11:07:01Z",
        tables={"types": ("types-v1", LOCALIZED_SCHEMA, records)},
    )
    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(release)
        with pytest.raises(ReleaseIntegrityError) as error:
            database.get_record("types", record_id, localized="de")

    message = str(error.value)
    assert "release 'bad'" in message
    assert "dataset 'types'" in message
    assert f"record {record_id}" in message
    assert field_path in message


def test_database_uses_selected_release_schema_for_reused_data(
    tmp_path: Path,
) -> None:
    """Schema-only release changes control localization of reused record data."""
    first = _write_localized_release(tmp_path, release_id="r1")
    unlocalized_schema: dict[str, object] = {
        **LOCALIZED_SCHEMA,
        "properties": {
            **cast(dict[str, object], LOCALIZED_SCHEMA["properties"]),
            "title": {
                "type": "object",
                "properties": {"de": {"type": "string"}, "en": {"type": "string"}},
            },
        },
    }
    second = _write_localized_release(
        tmp_path, release_id="r2", schema=unlocalized_schema
    )

    with SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database:
        database.sync(first)
        database.sync(second)

        assert database.get_record("types", 1, localized="de") == {
            "id": 1,
            "title": {"de": "Titel", "en": "Title"},
            "nested": {
                "labels": ["Array label"],
                "aliases": {"primary": "Alias"},
            },
            "unrelated": {"en": "Keep this map"},
        }
        assert database.get_record("types", 1, release="r1", localized="de") == {
            "id": 1,
            "title": "Titel",
            "nested": {
                "labels": ["Array label"],
                "aliases": {"primary": "Alias"},
            },
            "unrelated": {"en": "Keep this map"},
        }


def test_file_store_localizes_incrementally_and_reports_bad_values(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """File-store iteration localizes records without collecting the dataset."""
    release = _write_localized_release(tmp_path)
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(release)

    records = list(store.iter_records("types", localized=LocalizedLanguage.DE))
    assert records == [
        {
            "id": 1,
            "title": "Titel",
            "nested": {
                "labels": ["Array label"],
                "aliases": {"primary": "Alias"},
            },
            "unrelated": {"en": "Keep this map"},
        },
        {"id": 2, "title": "English title", "subtitle": None},
        {"id": 3, "title": "NotAvailable"},
    ]
    assert "line 2" in caplog.text
    assert "$.subtitle" in caplog.text

    converted = list(
        store.iter_records(
            "types",
            localized="de",
            converter=lambda record: record["title"],
        )
    )
    assert converted == ["Titel", "English title", "NotAvailable"]

    broken = _write_release(
        tmp_path / "broken-release",
        release_id="bad",
        release_date="2026-12-01T11:07:01Z",
        tables={"types": ("types-v1", LOCALIZED_SCHEMA, [{"id": 9, "title": None}])},
    )
    broken_store = SdeFileStore.init(tmp_path / "broken-store", tenant="test")
    broken_store.sync(broken)
    iterator = broken_store.iter_records("types", localized="de")
    with pytest.raises(FileStoreIntegrityError) as error:
        next(iterator)
    assert "release 'bad'" in str(error.value)
    assert "line 1" in str(error.value)
    assert "$.title" in str(error.value)


def test_file_store_uses_selected_release_schema_for_reused_data(
    tmp_path: Path,
) -> None:
    """File-store localization uses the requested snapshot's schema."""
    first = _write_localized_release(tmp_path, release_id="r1")
    unlocalized_schema: dict[str, object] = {
        **LOCALIZED_SCHEMA,
        "properties": {
            **cast(dict[str, object], LOCALIZED_SCHEMA["properties"]),
            "title": {
                "type": "object",
                "properties": {"de": {"type": "string"}, "en": {"type": "string"}},
            },
        },
    }
    second = _write_localized_release(
        tmp_path, release_id="r2", schema=unlocalized_schema
    )
    store = SdeFileStore.init(tmp_path / "store", tenant="test")
    store.sync(first)
    store.sync(second)

    current = next(store.iter_records("types", localized="de"))
    retained = next(store.iter_records("types", release="r1", localized="de"))

    assert current["title"] == {"de": "Titel", "en": "Title"}
    assert current["nested"] == {
        "labels": ["Array label"],
        "aliases": {"primary": "Alias"},
    }
    assert retained["title"] == "Titel"
    assert retained["nested"] == {
        "labels": ["Array label"],
        "aliases": {"primary": "Alias"},
    }


@pytest.mark.parametrize(
    ("container", "value", "expected"),
    [
        (
            {"type": ["array", "null"], "items": {"$ref": "#/$defs/Localized"}},
            [{"en": "Title", "de": "Titel"}],
            ["Titel"],
        ),
        (
            {
                "type": ["null", "object"],
                "properties": {"name": {"$ref": "#/$defs/Localized"}},
            },
            {"name": {"en": "Title", "de": "Titel"}},
            {"name": "Titel"},
        ),
    ],
)
def test_localization_traverses_nullable_containers(
    container: dict[str, object], value: object, expected: object
) -> None:
    """Type-list nullable containers localize their contents and keep nulls."""
    plan = prepare_localization(
        {**LOCALIZED_SCHEMA, "properties": {"field": container}},
        LocalizedLanguage.DE,
    )

    assert plan.apply({"field": value}, release_id="r1", dataset="types") == {
        "field": expected
    }
    assert plan.apply({"field": None}, release_id="r1", dataset="types") == {
        "field": None
    }


def test_localization_rejects_localized_values_in_other_type_lists() -> None:
    """Unsupported type unions fail instead of returning unlocalized values."""
    schema: dict[str, object] = {
        **LOCALIZED_SCHEMA,
        "properties": {
            "field": {
                "type": ["array", "string"],
                "items": {"$ref": "#/$defs/Localized"},
            }
        },
    }

    with pytest.raises(ValueError, match="unsupported"):
        prepare_localization(schema, LocalizedLanguage.DE)


def test_localization_updates_decoded_records_without_copying() -> None:
    """Records are changed in place, so no second copy of a dataset is built."""
    plan = prepare_localization(LOCALIZED_SCHEMA, LocalizedLanguage.DE)
    labels: list[object] = [{"en": "Label", "de": "Etikett"}]
    record: dict[str, object] = {"id": 1, "nested": {"labels": labels}}

    result = plan.apply(record, release_id="r1", dataset="types")

    assert result is record
    assert labels == ["Etikett"]


@pytest.mark.parametrize("reference_first", [True, False])
def test_localization_follows_recursive_schemas(reference_first: bool) -> None:
    """Localized values are found at any depth of a self-referencing schema."""
    members: list[tuple[str, object]] = [
        ("child", {"$ref": "#/$defs/Node"}),
        ("name", {"$ref": "#/$defs/Localized"}),
    ]
    if not reference_first:
        members.reverse()
    schema: dict[str, object] = {
        "type": "object",
        "properties": {"tree": {"$ref": "#/$defs/Node"}},
        "$defs": {
            **cast(dict[str, object], LOCALIZED_SCHEMA["$defs"]),
            "Node": {"type": "object", "properties": dict(members)},
        },
    }
    plan = prepare_localization(schema, LocalizedLanguage.DE)

    assert plan.apply(
        {"tree": {"child": {"child": {"name": {"en": "Leaf", "de": "Blatt"}}}}},
        release_id="r1",
        dataset="types",
    ) == {"tree": {"child": {"child": {"name": "Blatt"}}}}


def test_localized_language_rejects_invalid_selector(tmp_path: Path) -> None:
    """Unsupported or case-mismatched selectors are not treated as fallback."""
    with (
        SdeDatabase.init(tmp_path / "sde.db", tenant="test") as database,
        pytest.raises(ValueError, match="de"),
    ):
        database.get_record("types", 1, localized="DE")
