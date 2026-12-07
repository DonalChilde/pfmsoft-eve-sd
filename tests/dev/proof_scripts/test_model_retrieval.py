"""Tests for the full-dataset model retrieval proof script."""

import importlib
import json
import subprocess
import sys
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import msgspec
import pytest

from pfmsoft.eve_sd import SdeDatabase
from tests.pfmsoft.eve_sd.database.test_queries import _write_release

SCRIPT = Path(__file__).resolve().parents[3] / "dev/proof-scripts/model_retrieval.py"


@pytest.fixture
def proof(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Import the standalone script without running its CLI."""
    monkeypatch.syspath_prepend(str(SCRIPT.parent))
    return importlib.import_module("model_retrieval")


def test_plain_preserves_nested_values_and_omits_only_missing(
    proof: ModuleType,
) -> None:
    """Normalization preserves explicit nulls, enum values, and nested objects."""

    class State(IntEnum):
        active = 1

    @dataclass
    class Child:
        state: State
        absent: object = sentinel("MISSING")
        nullable: str | None = None

    class Record(msgspec.Struct):
        children: list[Child]
        absent: object = msgspec.UNSET

    child = Child(State.active)
    assert proof.to_plain({"record": Record([child])}, missing=child.absent) == {
        "record": {"children": [{"state": 1, "nullable": None}]}
    }
    assert proof.to_plain([False, 1.5, "x", None], missing=msgspec.UNSET) == [
        False,
        1.5,
        "x",
        None,
    ]


@pytest.mark.parametrize("records", [[], [(1, {"id": 1, "nested": {"x": None}})]])
def test_benchmark_times_full_reads_and_checks_values(
    proof: ModuleType, records: list[tuple[int, dict[str, object]]]
) -> None:
    """The benchmark uses a full raw read and a converter-enabled read."""
    database = Mock(spec=SdeDatabase)
    database.get_records.return_value = records
    converter = Mock(side_effect=lambda record: record)
    rows = proof.benchmark_dataset(
        database,
        dataset="types",
        release="release-1",
        expected_count=len(records),
        converters={"typeddict": (converter, msgspec.UNSET)},
        repeat=1,
    )
    assert database.get_records.call_count == 2
    database.get_records.assert_any_call("types", release="release-1")
    database.get_records.assert_any_call(
        "types", release="release-1", converter=converter
    )
    assert rows[0]["records"] == len(records)
    assert rows[0]["raw_seconds"] >= 0
    assert rows[0]["converted_seconds"] >= 0
    assert rows[0]["format"] == "typeddict"


@pytest.mark.parametrize(
    ("raw", "converted", "expected_count"),
    [
        ([(1, {"id": 1})], [(1, {"id": 2})], 1),
        ([(1, {"id": 1})], [("1", {"id": 1})], 1),
        ([(1, {"id": 1})], [], 1),
        ([], [], 1),
    ],
)
def test_benchmark_rejects_data_loss(
    proof: ModuleType,
    raw: list[tuple[int | str, dict[str, object]]],
    converted: list[tuple[int | str, dict[str, object]]],
    expected_count: int,
) -> None:
    """Count, key, and value changes fail instead of reporting success."""
    database = Mock(spec=SdeDatabase)
    database.get_records.side_effect = [raw, converted]
    with pytest.raises(ValueError, match="types"):
        proof.benchmark_dataset(
            database,
            dataset="types",
            release="release-1",
            expected_count=expected_count,
            converters={"typeddict": (dict, msgspec.UNSET)},
            repeat=1,
        )


def test_cli_generates_and_exercises_all_formats(tmp_path: Path) -> None:
    """A real database produces importable models and complete timing reports."""
    schema: dict[str, object] = {
        "type": "object",
        "x-sde-key": "id",
        "properties": {
            "id": {"type": "integer"},
            "note": {"type": ["string", "null"]},
        },
        "required": ["id"],
        "additionalProperties": False,
    }
    release = _write_release(
        tmp_path,
        release_id="release-1",
        release_date="2026-12-01T11:07:01Z",
        tables={
            "types": ("v1", schema, [{"id": 1}, {"id": 2, "note": None}]),
            "empty": ("v1", schema, []),
        },
    )
    database_path = tmp_path / "sde.sqlite"
    with SdeDatabase.create(database_path, tenant="test") as database:
        database.import_release(release)
    output = tmp_path / "output"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(database_path),
            "--output",
            str(output),
            "--repeat",
            "2",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    (report_path,) = output.glob("*/timings.json")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["release"] == "release-1"
    assert report["verified"] is True
    assert len(report["timings"]) == 12
    assert {row["format"] for row in report["timings"]} == {
        "dataclass",
        "msgspec",
        "typeddict",
    }
    assert {row["repeat"] for row in report["timings"]} == {1, 2}
    for format_name in ("dataclass", "msgspec", "typeddict"):
        assert (
            report_path.parent / "generated" / f"eve_sde_{format_name}" / "models.py"
        ).is_file()
    assert (report_path.parent / "timings.csv").is_file()
    assert "Verified" in result.stdout
