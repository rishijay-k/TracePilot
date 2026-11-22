import csv
import json
import sys
import uuid

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG_FILE = ROOT / "logs" / "pipeline_runs.jsonl"

REQUIRED_COLUMNS = {
    "order_id",
    "customer_id",
    "amount"
}


def check_pipeline(file_path):
    errors = []
    rows_checked = 0

    if not file_path.is_file():
        errors.append("Input file does not exist")

    else:
        try:
            with file_path.open(newline="") as file:
                reader = csv.DictReader(file)
                columns = set(reader.fieldnames or [])

                missing = REQUIRED_COLUMNS - columns

                if missing:
                    errors.append(
                        "Missing required columns: "
                        + ", ".join(sorted(missing))
                    )
                else:
                    for row in reader:
                        rows_checked += 1

                        if not all(
                            row.get(col)
                            for col in REQUIRED_COLUMNS
                        ):
                            errors.append(
                                f"Empty required value at "
                                f"data row {rows_checked}"
                            )

                    if rows_checked == 0:
                        errors.append("Dataset is empty")

        except (OSError, UnicodeError, csv.Error) as exc:
            errors.append(f"Unable to read CSV: {exc}")

    status = "FAILED" if errors else "PASSED"

    report = {
        "run_id": str(uuid.uuid4()),
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "file": str(file_path),
        "status": status,
        "rows_checked": rows_checked,
        "errors": errors
    }

    LOG_FILE.parent.mkdir(
        parents=True, exist_ok=True
    )

    with LOG_FILE.open("a") as log:
        log.write(json.dumps(report) + "\n")

    print(f"Status: {status}")
    print(f"Rows checked: {rows_checked}")

    for error in errors:
        print(f"Detected problem: {error}")

    print("Execution report saved.")

    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python monitor.py <csv_file>")
        sys.exit(2)

    input_file = Path(sys.argv[1]).resolve()
    sys.exit(check_pipeline(input_file))
