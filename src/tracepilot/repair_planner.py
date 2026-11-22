import csv
import hashlib
import io
import json
import uuid

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .investigator import ROOT


RAW_DIR = ROOT / "data" / "raw"
INCIDENT_DIR = ROOT / "logs" / "incidents"
REPORT_DIR = ROOT / "logs" / "repair_previews"

EXPECTED_COLUMNS = {
    "order_id",
    "customer_id",
    "amount"
}

INPUT_COLUMNS = {
    "order_id",
    "customer_key",
    "amount"
}

MAX_BYTES = 2_000_000
MAX_ROWS = 10_000


def file_hash(content):
    return hashlib.sha256(content).hexdigest()


def safe_source(source_file, allowed_root):
    """Accept only CSV files inside the permitted folder."""

    root = Path(allowed_root).resolve(strict=True)
    path = Path(source_file).resolve(strict=True)

    if root not in path.parents:
        raise ValueError("Source is outside the allowed folder")

    if not path.is_file() or path.suffix.lower() != ".csv":
        raise ValueError("Only CSV source files are allowed")

    return path


def read_source(path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Source file exceeds safety limit")

    content = path.read_bytes()

    if len(content) > MAX_BYTES:
        raise ValueError("Source file exceeds safety limit")

    text = content.decode("utf-8-sig")

    reader = csv.reader(
        io.StringIO(text, newline=""),
        strict=True
    )

    header = next(reader, [])

    if (
        len(header) != len(set(header))
        or set(header) != INPUT_COLUMNS
    ):
        raise ValueError("Unexpected or duplicate CSV columns")

    return content, header


def create_plan(incident, allowed_root=RAW_DIR):
    """Create an allowlisted, non-executable repair plan."""

    evidence = incident.get("evidence") or {}

    if incident.get("issue_type") != "SCHEMA_MISMATCH":
        raise ValueError("Unsupported incident type")

    if evidence.get("missing_columns") != ["customer_id"]:
        raise ValueError("Missing-column evidence does not match")

    if evidence.get("unexpected_columns") != ["customer_key"]:
        raise ValueError("Unexpected-column evidence does not match")

    source = safe_source(
        incident["source_file"],
        allowed_root
    )

    content, header = read_source(source)

    output_header = [
        "customer_id" if col == "customer_key" else col
        for col in header
    ]

    return {
        "plan_id": "PLAN-" + str(uuid.uuid4()),
        "incident_id": incident["incident_id"],
        "created_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "action": "RENAME_COLUMN_PREVIEW",
        "source_file": str(source),
        "source_sha256": file_hash(content),
        "mapping": {
            "customer_key": "customer_id"
        },
        "expected_input_columns": header,
        "expected_output_columns": output_header,
        "execution_mode": "MEMORY_ONLY",
        "requires_human_verification": True,
        "production_execution_allowed": False
    }


def dry_run(plan, allowed_root=RAW_DIR):
    """Validate the proposed change without saving data."""

    if (
        plan.get("action") != "RENAME_COLUMN_PREVIEW"
        or plan.get("mapping") != {
            "customer_key": "customer_id"
        }
        or plan.get("execution_mode") != "MEMORY_ONLY"
        or plan.get("production_execution_allowed") is not False
    ):
        raise ValueError("Repair action is not allowlisted")

    source = safe_source(
        plan["source_file"],
        allowed_root
    )

    content, header = read_source(source)

    if file_hash(content) != plan["source_sha256"]:
        raise ValueError(
            "Source changed after plan creation"
        )

    if header != plan["expected_input_columns"]:
        raise ValueError("Source schema changed")

    expected_output = [
        "customer_id" if col == "customer_key" else col
        for col in header
    ]

    if (
        expected_output != plan["expected_output_columns"]
        or set(expected_output) != EXPECTED_COLUMNS
    ):
        raise ValueError("Invalid proposed output schema")

    text = content.decode("utf-8-sig")

    reader = csv.DictReader(
        io.StringIO(text, newline=""),
        strict=True
    )

    checked = 0
    order_ids = set()

    for row in reader:
        checked += 1

        if checked > MAX_ROWS:
            raise ValueError("Row safety limit exceeded")

        if (
            None in row
            or any(row.get(col) is None for col in header)
        ):
            raise ValueError("Malformed CSV record")

        # Transformation happens in memory only.
        transformed = {
            (
                "customer_id"
                if col == "customer_key"
                else col
            ): row[col]
            for col in header
        }

        if any(
            not str(transformed[col]).strip()
            for col in EXPECTED_COLUMNS
        ):
            raise ValueError("Empty required value")

        order_id = transformed["order_id"]

        if order_id in order_ids:
            raise ValueError("Duplicate order ID")

        order_ids.add(order_id)

        try:
            amount = Decimal(
                transformed["amount"]
            )

            if not amount.is_finite() or amount < 0:
                raise ValueError("Invalid order amount")

        except InvalidOperation:
            raise ValueError(
                "Invalid order amount"
            ) from None

    if checked == 0:
        raise ValueError("No records to validate")

    # Check that the original source still matches.
    if file_hash(source.read_bytes()) != plan["source_sha256"]:
        raise ValueError(
            "Source changed during validation"
        )

    return {
        "plan_id": plan["plan_id"],
        "status": "DRY_RUN_PASSED",
        "records_checked": checked,
        "missing_output_columns": [],
        "source_unchanged": True,
        "production_execution_allowed": False,
        "next_action": (
            "Human engineer must verify the "
            "upstream schema before any repair "
            "can be considered."
        )
    }


def main():
    reports = sorted(
        INCIDENT_DIR.glob("INC-*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )

    incident = None

    for path in reports:
        candidate = json.loads(
            path.read_text(encoding="utf-8")
        )

        if candidate.get("issue_type") == "SCHEMA_MISMATCH":
            incident = candidate
            break

    if incident is None:
        print("No schema-mismatch incident available.")
        return

    try:
        plan = create_plan(incident)
        result = dry_run(plan)

    except (ValueError, OSError, csv.Error) as exc:
        print("REPAIR PLAN REJECTED:", exc)
        raise SystemExit(1) from None

    REPORT_DIR.mkdir(
        parents=True, exist_ok=True
    )

    report = {
        "plan": plan,
        "validation": result
    }

    output = REPORT_DIR / (
        plan["plan_id"] + ".json"
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("TracePilot Safe Repair Planner")
    print("------------------------------")
    print("Incident:", plan["incident_id"])
    print("Action:", plan["action"])
    print("Status:", result["status"])
    print("Records checked:", result["records_checked"])
    print("Source unchanged:", result["source_unchanged"])
    print(
        "Production execution allowed:",
        result["production_execution_allowed"]
    )
    print("Validation report saved.")


if __name__ == "__main__":
    main()
