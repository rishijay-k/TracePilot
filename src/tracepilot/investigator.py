import csv
import json
import uuid

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

LOG_FILE = ROOT / "logs" / "pipeline_runs.jsonl"
INCIDENT_DIR = ROOT / "logs" / "incidents"

REQUIRED_COLUMNS = {
    "order_id",
    "customer_id",
    "amount"
}


def investigate(log_file=LOG_FILE, incident_dir=INCIDENT_DIR):
    log_file = Path(log_file)
    incident_dir = Path(incident_dir)

    if not log_file.exists():
        raise FileNotFoundError(
            f"Pipeline log missing: {log_file}"
        )

    with log_file.open() as file:
        runs = [
            json.loads(line)
            for line in file
            if line.strip()
        ]

    failed_runs = [
        run for run in runs
        if run.get("status") == "FAILED"
    ]

    if not failed_runs:
        return None

    failure = failed_runs[-1]

    run_id = str(uuid.UUID(failure["run_id"]))
    incident_id = f"INC-{run_id}"

    output = incident_dir / f"{incident_id}.json"

    if output.exists():
        return json.loads(output.read_text())

    source = Path(failure["file"])

    try:
        with source.open(newline="") as file:
            actual_columns = next(csv.reader(file), [])
        read_error = None

    except (OSError, UnicodeError, csv.Error) as error:
        actual_columns = []
        read_error = str(error)

    missing = sorted(
        REQUIRED_COLUMNS - set(actual_columns)
    )

    unexpected = sorted(
        set(actual_columns) - REQUIRED_COLUMNS
    )

    possible_rename = (
        "customer_id" in missing
        and "customer_key" in unexpected
    )

    if read_error:
        issue_type = "SOURCE_READ_FAILURE"
        hypothesis = "The source file could not be read."

    elif missing:
        issue_type = "SCHEMA_MISMATCH"

        if possible_rename:
            hypothesis = (
                "customer_id may have been renamed "
                "to customer_key. Verification required."
            )
        else:
            hypothesis = (
                "Required columns are missing."
            )

    else:
        issue_type = "DATA_VALIDATION_FAILURE"
        hypothesis = (
            "The pipeline failed a data validation rule."
        )

    incident = {
        "incident_id": incident_id,
        "pipeline_run_id": run_id,
        "created_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "OPEN",
        "severity": "HIGH",
        "issue_type": issue_type,
        "source_file": str(source),
        "evidence": {
            "monitor_errors": failure.get("errors", []),
            "expected_columns": sorted(REQUIRED_COLUMNS),
            "actual_columns": actual_columns,
            "missing_columns": missing,
            "unexpected_columns": unexpected,
            "read_error": read_error
        },
        "analysis": {
            "hypothesis": hypothesis,
            "possible_rename": possible_rename,
            "root_cause_confirmed": False
        },
        "recommended_action": (
            "Review the schema change and validate "
            "a proposed mapping before approval."
        ),
        "approval_required": True,
        "repair_executed": False
    }

    incident_dir.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(incident, indent=2)
    )

    return incident


if __name__ == "__main__":
    incident = investigate()

    if incident:
        print("TracePilot Investigation")
        print("------------------------")
        print("Status:", incident["status"])
        print("Issue:", incident["issue_type"])
        print(
            "Hypothesis:",
            incident["analysis"]["hypothesis"]
        )
        print("Incident report saved.")
    else:
        print("No failed pipeline runs found.")
