import csv
import json
from pathlib import Path

from .repair_planner import RAW_DIR, REPORT_DIR, dry_run

MAX_REPORT_BYTES = 1_000_000


def read_previews(folder=REPORT_DIR):
    """Read saved repair reports without executing repairs."""

    folder = Path(folder)

    if not folder.exists():
        return [], []

    if not folder.is_dir():
        return [], ["Preview location is not a folder"]

    previews = []
    warnings = []

    for path in sorted(folder.glob("PLAN-*.json")):
        try:
            if path.is_symlink():
                raise ValueError("Symbolic links are not allowed")

            if path.stat().st_size > MAX_REPORT_BYTES:
                raise ValueError("Report is too large")

            report = json.loads(
                path.read_text(encoding="utf-8")
            )

            if not isinstance(report, dict):
                raise ValueError("Invalid report")

            plan = report.get("plan")
            validation = report.get("validation")

            if not isinstance(plan, dict):
                raise ValueError("Missing repair plan")

            if not isinstance(validation, dict):
                raise ValueError("Missing validation")

            if (
                plan.get("plan_id") != path.stem
                or validation.get("plan_id") != path.stem
            ):
                raise ValueError("Plan IDs do not match")

            for field in (
                "incident_id",
                "source_file",
                "created_at_utc"
            ):
                if not isinstance(plan.get(field), str):
                    raise ValueError(f"Invalid field: {field}")

            if not isinstance(
                validation.get("status"), str
            ):
                raise ValueError("Missing validation status")

            for field in (
                "expected_input_columns",
                "expected_output_columns"
            ):
                columns = plan.get(field)

                if (
                    not isinstance(columns, list)
                    or not all(
                        isinstance(col, str)
                        for col in columns
                    )
                ):
                    raise ValueError(f"Invalid schema: {field}")

            previews.append(report)

        except (OSError, UnicodeError, ValueError) as exc:
            warnings.append(f"{path.name}: {exc}")

    previews.sort(
        key=lambda report: report["plan"]["created_at_utc"],
        reverse=True
    )

    return previews, warnings


def schema_comparison(report):
    plan = report["plan"]

    before = plan["expected_input_columns"]
    after = plan["expected_output_columns"]

    if len(before) != len(after):
        return []

    return [
        {
            "Original column": old,
            "Proposed column": new,
            "Change": (
                "Rename" if old != new else "Unchanged"
            )
        }
        for old, new in zip(before, after)
    ]


def revalidate_preview(report, allowed_root=RAW_DIR):
    """Recheck the source without writing repaired data."""

    try:
        result = dry_run(
            report["plan"],
            allowed_root=allowed_root
        )
        return True, result

    except (
        KeyError,
        TypeError,
        ValueError,
        OSError,
        UnicodeError,
        csv.Error
    ) as exc:
        return False, str(exc)
