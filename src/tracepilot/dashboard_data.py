import json
from pathlib import Path


def read_pipeline_runs(path):
    """Read recorded pipeline executions."""

    path = Path(path)
    records = []
    warnings = []

    if not path.exists():
        return records, warnings

    with path.open(encoding="utf-8") as file:
        for number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)

                if not isinstance(record, dict):
                    raise ValueError("Not a JSON object")

                records.append(record)

            except (json.JSONDecodeError, ValueError) as exc:
                warnings.append(
                    f"Invalid log line {number}: {exc}"
                )

    return list(reversed(records)), warnings


def read_json_reports(folder):
    """Read saved incident and AI review reports."""

    folder = Path(folder)
    records = []
    warnings = []

    if not folder.exists():
        return records, warnings

    paths = sorted(
        folder.glob("*.json"),
        key=lambda path: path.stat().st_mtime,
        reverse=True
    )

    for path in paths[:200]:
        try:
            record = json.loads(
                path.read_text(encoding="utf-8")
            )

            if not isinstance(record, dict):
                raise ValueError("Not a JSON object")

            record["_report_filename"] = path.name
            records.append(record)

        except (
            OSError,
            json.JSONDecodeError,
            ValueError
        ) as exc:
            warnings.append(
                f"Could not read {path.name}: {exc}"
            )

    return records, warnings
