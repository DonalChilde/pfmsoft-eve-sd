"""Generate all model formats and verify/time complete dataset retrievals."""

import argparse
import csv
import gc
import importlib
import json
import platform
import sqlite3
import sys
from collections.abc import Callable, Sequence
from dataclasses import fields, is_dataclass
from datetime import UTC, datetime
from enum import IntEnum
from pathlib import Path
from tempfile import mkdtemp
from time import perf_counter
from types import ModuleType
from typing import TypedDict, cast

import msgspec

from pfmsoft.eve_sd import SdeDatabase
from pfmsoft.eve_sd.model_generation import ModelFormat

FORMATS: tuple[ModelFormat, ...] = ("typeddict", "dataclass", "msgspec")
type Converter = Callable[[dict[str, object]], object]


class Timing(TypedDict):
    """One full retrieval comparison; the raw baseline is shared by formats."""

    dataset: str
    format: ModelFormat
    repeat: int
    records: int
    raw_seconds: float
    converted_seconds: float


def to_plain(value: object, *, missing: object) -> object:
    """Normalize generated objects, omitting unset fields but preserving nulls."""
    match value:
        case IntEnum():
            return int(value)
        case dict():
            mapping = cast(dict[object, object], value)
            return {
                key: to_plain(item, missing=missing) for key, item in mapping.items()
            }
        case list():
            return [
                to_plain(item, missing=missing) for item in cast(list[object], value)
            ]
        case msgspec.Struct():
            names = value.__struct_fields__
        case _ if is_dataclass(value) and not isinstance(value, type):
            names = tuple(field.name for field in fields(value))
        case _:
            return value
    return {
        name: to_plain(item, missing=missing)
        for name in names
        if (item := getattr(value, name)) is not missing and item is not msgspec.UNSET
    }


def benchmark_dataset(
    database: SdeDatabase,
    *,
    dataset: str,
    release: str,
    expected_count: int,
    converters: dict[ModelFormat, tuple[Converter, object]],
    repeat: int,
) -> list[Timing]:
    """Time full reads, then verify every converted key/value outside the timer.

    Each trial retrieves one raw baseline and one full result per format.
    Only one converted result is kept alongside the baseline at a time.

    Raises:
        ValueError: If repeat is invalid or retrieved counts, keys, or values differ.
    """
    if repeat < 1:
        raise ValueError("repeat must be positive.")
    timings: list[Timing] = []
    for trial in range(1, repeat + 1):
        gc.collect()
        start = perf_counter()
        raw = database.get_records(dataset, release=release)
        raw_seconds = perf_counter() - start
        if len(raw) != expected_count:
            raise ValueError(
                f"{dataset}: expected {expected_count} raw records, got {len(raw)}."
            )
        for format_name, (converter, missing) in converters.items():
            print(f"Reading {dataset} / {format_name} / trial {trial}", flush=True)
            gc.collect()
            start = perf_counter()
            converted = database.get_records(
                dataset, release=release, converter=converter
            )
            converted_seconds = perf_counter() - start
            if len(converted) != expected_count:
                raise ValueError(
                    f"{dataset}/{format_name}: expected {expected_count} "
                    f"converted records, got {len(converted)}."
                )
            for (raw_key, original), (key, record) in zip(raw, converted, strict=True):
                if type(raw_key) is not type(key) or raw_key != key:
                    raise ValueError(
                        f"{dataset}/{format_name}: key mismatch {raw_key!r} != {key!r}."
                    )
                if to_plain(record, missing=missing) != original:
                    raise ValueError(
                        f"{dataset}/{format_name}: value mismatch at key {key!r}."
                    )
            timing: Timing = {
                "dataset": dataset,
                "format": format_name,
                "repeat": trial,
                "records": len(converted),
                "raw_seconds": raw_seconds,
                "converted_seconds": converted_seconds,
            }
            timings.append(timing)
            print(
                f"  {len(converted):>8,} records | raw {raw_seconds:.6f}s | "
                f"converted {converted_seconds:.6f}s | verified",
                flush=True,
            )
            del converted
        del raw
    return timings


def main(argv: Sequence[str] | None = None) -> None:
    """Generate packages, benchmark the selected release, and persist reports."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="Existing SDE SQLite database.")
    parser.add_argument("--release", help="Retained release ID; default: current.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "proof-output",
        help="Parent for a new, unique run directory (default: proof-output).",
    )
    parser.add_argument(
        "--repeat", type=int, default=1, help="Full retrieval trials per dataset."
    )
    args = parser.parse_args(argv)
    if args.repeat < 1:
        parser.error("--repeat must be positive")

    with SdeDatabase.open(args.database) as database:
        release = database.get_release(args.release)
        datasets = database.list_datasets(release.release_id)
        args.output.expanduser().mkdir(parents=True, exist_ok=True)
        output = Path(
            mkdtemp(
                prefix=f"models-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-",
                dir=args.output.expanduser(),
            )
        ).resolve()
        print(f"Output: {output}", flush=True)
        print(
            f"Generating {', '.join(FORMATS)} for {release.release_id}: "
            f"{len(datasets)} datasets, "
            f"{sum(item.record_count for item in datasets):,} records",
            flush=True,
        )
        start = perf_counter()
        generated = database.generate_models(
            output=output / "generated",
            formats=FORMATS,
            release=release.release_id,
        )
        generation_seconds = perf_counter() - start
        sys.path.insert(0, str(generated.output))
        modules: dict[ModelFormat, ModuleType] = {
            format_name: importlib.import_module(f"eve_sde_{format_name}.converters")
            for format_name in FORMATS
        }
        timings: list[Timing] = []
        for dataset in datasets:
            converters: dict[ModelFormat, tuple[Converter, object]] = {}
            for format_name, module in modules.items():
                converter = getattr(module, dataset.name)
                if not callable(converter):
                    raise TypeError(f"{format_name}.{dataset.name} is not callable.")
                missing = (
                    module.models.MISSING
                    if format_name == "dataclass"
                    else msgspec.UNSET
                )
                converters[format_name] = (cast(Converter, converter), missing)
            timings.extend(
                benchmark_dataset(
                    database,
                    dataset=dataset.name,
                    release=release.release_id,
                    expected_count=dataset.record_count,
                    converters=converters,
                    repeat=args.repeat,
                )
            )
        report: dict[str, object] = {
            "database": str(database.path.resolve()),
            "release": release.release_id,
            "build_number": release.build_number,
            "tenant": database.tenant,
            "python": sys.version,
            "platform": platform.platform(),
            "sqlite": sqlite3.sqlite_version,
            "msgspec": msgspec.__version__,
            "generation_seconds": generation_seconds,
            "verified": True,
            "method": (
                "Wall-clock get_records() including SQLite read, JSON decoding, "
                "and optional conversion; full lists, no filters. Raw baseline "
                "shared across formats per dataset/trial. GC collected before "
                "each read, normal GC enabled during reads. Imports, validation, "
                "and result disposal excluded. No cache flushing or warmup; "
                "raw always first, then typeddict, dataclass, msgspec."
            ),
            "timings": timings,
        }
        (output / "timings.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
        with (output / "timings.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(Timing.__annotations__))
            writer.writeheader()
            writer.writerows(timings)
        print(f"\nGeneration: {generation_seconds:.3f}s")
        for format_name in FORMATS:
            selected = [row for row in timings if row["format"] == format_name]
            raw_total = sum(row["raw_seconds"] for row in selected)
            converted_total = sum(row["converted_seconds"] for row in selected)
            print(
                f"{format_name:10} total over {args.repeat} trial(s): "
                f"raw {raw_total:.3f}s | converted {converted_total:.3f}s"
            )
        print(f"Verified all records. Reports: {output / 'timings.json'}")
        print(f"CSV: {output / 'timings.csv'}")


if __name__ == "__main__":
    main()
