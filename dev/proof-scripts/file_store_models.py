"""Generate and exercise model packages against a file-store release.

Each dataset and trial times a full raw read and a converted read per format.
A separate untimed read converts and verifies every record again. The generated
packages and model-exercise.json report are kept in a unique output directory.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from tempfile import mkdtemp

from pfmsoft.eve_sd import ModelExerciseError, ModelExerciseOptions
from pfmsoft.eve_sd.file_store import SdeFileStore
from pfmsoft.eve_sd.model_generation import ModelExerciseReport, ModelFormat

FORMATS: tuple[ModelFormat, ...] = ("typeddict", "dataclass", "msgspec")


def main(argv: Sequence[str] | None = None) -> int:
    """Run a file-store exercise and print the completed report's outcome."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("store", type=Path, help="Existing file-store directory.")
    parser.add_argument("--release", help="Retained release ID; default: current.")
    parser.add_argument(
        "--dataset",
        action="append",
        help="Dataset to exercise; repeat to select multiple datasets.",
    )
    parser.add_argument(
        "--repeat", type=int, default=1, help="Full retrieval trials per dataset."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "proof-output",
        help="Parent for a unique run directory (default: proof-output).",
    )
    args = parser.parse_args(argv)
    if args.repeat < 1:
        parser.error("--repeat must be positive")

    store = SdeFileStore.open(args.store)
    args.output.expanduser().mkdir(parents=True, exist_ok=True)
    output = Path(mkdtemp(prefix="file-store-models-", dir=args.output.expanduser()))
    print(f"Output: {output}", flush=True)
    try:
        result = store.generate_models(
            output=output,
            formats=FORMATS,
            datasets=tuple(args.dataset) if args.dataset else None,
            release=args.release,
            exercise=ModelExerciseOptions(repeats=args.repeat),
        )
    except ModelExerciseError as error:
        report = error.report
        report_path = error.result.exercise_report_path
    else:
        report = result.exercise_report
        report_path = result.exercise_report_path
        if report is None or report_path is None:
            raise RuntimeError("Model exercising did not produce a report.")

    print_report(report, report_path=report_path)
    return 0 if report.success else 1


def print_report(report: ModelExerciseReport, *, report_path: Path | None) -> None:
    """Display trial totals and any recorded failures."""
    print(f"Release: {report.release_id}")
    print(f"Report: {report_path}")
    print(
        f"Datasets: {len(report.datasets)} | trials: {len(report.trials)} | "
        f"passed: {sum(trial.status == 'passed' for trial in report.trials)} | "
        f"failures: {len(report.failures)}"
    )
    for summary in report.summaries:
        print(
            f"{summary.format}: {summary.complete_trials} complete trial(s), "
            f"raw median={summary.raw_median_seconds}, "
            f"converted median={summary.converted_median_seconds} seconds"
        )
    for failure in report.failures:
        print(
            f"FAIL {failure.dataset or 'source'} / {failure.format or '-'} / "
            f"{failure.stage}: {failure.message}",
            file=sys.stderr,
        )


if __name__ == "__main__":
    sys.exit(main())
