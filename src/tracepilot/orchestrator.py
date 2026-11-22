import argparse
import fcntl
import json
import uuid

from datetime import datetime, timezone
from pathlib import Path

from .investigator import ROOT, investigate
from .monitor import check_pipeline
from .operational_log import record_workflow_event
from .incident_store import import_incidents, list_incidents
from .repair_planner import (
    RAW_DIR,
    REPORT_DIR,
    create_plan,
    dry_run,
    safe_source,
)


MONITOR_LOG = ROOT / "logs" / "pipeline_runs.jsonl"
INCIDENT_DIR = ROOT / "logs" / "incidents"
RUN_DIR = ROOT / "logs" / "orchestration_runs"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def add_stage(report, name, status, **details):
    report["stages"].append({
        "name": name,
        "status": status,
        **details,
    })


def write_json(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(document, indent=2),
        encoding="utf-8",
    )

    temporary.replace(path)


def execute_stages(
    report,
    source_name,
    raw_dir,
    log_file,
    incident_dir,
    preview_dir,
):
    # Only accept a file name, never an arbitrary path.
    if (
        Path(source_name).name != source_name
        or not source_name.lower().endswith(".csv")
    ):
        raise ValueError("Invalid source file name")

    source = safe_source(
        Path(raw_dir) / source_name,
        raw_dir,
    )

    # 1. Monitor the existing source.
    before = (
        len(log_file.read_text(encoding="utf-8").splitlines())
        if log_file.exists()
        else 0
    )

    check_pipeline(source)

    if not log_file.exists():
        raise RuntimeError("Monitor log was not created")

    lines = log_file.read_text(
        encoding="utf-8"
    ).splitlines()

    if len(lines) <= before:
        raise RuntimeError(
            "Monitor did not append a new pipeline run"
        )

    run = json.loads(lines[-1])

    run_id = run.get("run_id")
    monitor_status = run.get("status")

    if not isinstance(run_id, str) or not run_id:
        raise RuntimeError("Monitor run ID is missing")

    if monitor_status not in ("PASSED", "FAILED"):
        raise RuntimeError("Unknown monitor status")

    if Path(str(run.get("file", ""))).name != source.name:
        raise RuntimeError(
            "Monitor result references a different source"
        )

    report["pipeline_run_id"] = run_id

    add_stage(
        report,
        "monitor",
        monitor_status,
        pipeline_run_id=run_id,
    )

    # Healthy data must not trigger incident creation.
    if monitor_status == "PASSED":
        report["status"] = "HEALTHY"
        return

    # 2. Investigate the current failed run.
    existing = set(incident_dir.glob("INC-*.json"))

    investigate()

    new_files = (
        set(incident_dir.glob("INC-*.json")) - existing
    )

    matching = []

    for path in new_files:
        incident = json.loads(
            path.read_text(encoding="utf-8")
        )

        if incident.get("pipeline_run_id") == run_id:
            matching.append(incident)

    if len(matching) != 1:
        raise RuntimeError(
            "Expected exactly one new incident "
            "for the current monitor run"
        )

    incident = matching[0]
    incident_id = incident["incident_id"]

    report["incident_id"] = incident_id

    add_stage(
        report,
        "investigation",
        "COMPLETED",
        incident_id=incident_id,
        issue_type=incident.get("issue_type"),
    )

    # 3. Persist incident without auto-approving it.
    import_incidents()

    stored = list_incidents()

    if not any(
        row["incident_id"] == incident_id
        for row in stored
    ):
        raise RuntimeError(
            "New incident was not persisted"
        )

    add_stage(
        report,
        "incident_storage",
        "COMPLETED",
        incident_id=incident_id,
    )

    # 4. Generate a strictly allowlisted repair preview.
    plan = create_plan(
        incident,
        allowed_root=raw_dir,
    )

    validation = dry_run(
        plan,
        allowed_root=raw_dir,
    )

    if validation.get("status") != "DRY_RUN_PASSED":
        raise RuntimeError(
            "Repair preview validation did not pass"
        )

    if validation.get(
        "production_execution_allowed"
    ) is not False:
        raise RuntimeError(
            "Unsafe execution permission detected"
        )

    # Save a report, never a repaired dataset.
    preview_path = (
        Path(preview_dir) /
        (plan["plan_id"] + ".json")
    )

    write_json(
        preview_path,
        {
            "plan": plan,
            "validation": validation,
        },
    )

    report["repair_plan_id"] = plan["plan_id"]

    add_stage(
        report,
        "repair_preview",
        "DRY_RUN_PASSED",
        records_checked=validation["records_checked"],
        production_execution_allowed=False,
    )

    report["status"] = "INCIDENT_VALIDATED"


def run_workflow(
    source_name="orders_broken.csv",
    *,
    raw_dir=RAW_DIR,
    log_file=MONITOR_LOG,
    incident_dir=INCIDENT_DIR,
    preview_dir=REPORT_DIR,
    run_dir=RUN_DIR,
):
    run_id = "FLOW-" + str(uuid.uuid4())

    report = {
        "orchestration_id": run_id,
        "started_at_utc": utc_now(),
        "source_file": source_name,
        "status": "RUNNING",
        "pipeline_run_id": None,
        "incident_id": None,
        "repair_plan_id": None,
        "production_execution_allowed": False,
        "stages": [],
    }

    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Prevent overlapping local orchestration runs.
        lock_path = run_dir / ".run.lock"

        with lock_path.open("a+") as lock:
            fcntl.flock(
                lock,
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )

            execute_stages(
                report,
                source_name,
                Path(raw_dir),
                Path(log_file),
                Path(incident_dir),
                Path(preview_dir),
            )

    except Exception as exc:
        report["status"] = "ERROR"
        report["error"] = (
            f"{type(exc).__name__}: {exc}"
        )

        add_stage(
            report,
            "orchestration_error",
            "ERROR",
            message=str(exc),
        )

    finally:
        report["finished_at_utc"] = utc_now()

        output = run_dir / (run_id + ".json")
        write_json(output, report)

        report["report_path"] = str(output)

        # Record a sanitized final workflow event.
        try:
            record_workflow_event(
                run_dir / "workflow_events.jsonl",
                run_id,
                report["status"],
                error=report.get("error"),
            )
        except OSError:
            print(
                "WARNING: Operational event log "
                "could not be written."
            )

    return report


def main():
    parser = argparse.ArgumentParser(
        description="TracePilot local pipeline orchestrator"
    )

    parser.add_argument(
        "--source",
        default="orders_broken.csv",
        help="CSV file name inside data/raw",
    )

    args = parser.parse_args()

    result = run_workflow(args.source)

    print("\nTracePilot Orchestration")
    print("------------------------")
    print("Workflow:", result["orchestration_id"])
    print("Status:", result["status"])

    for stage in result["stages"]:
        print(
            stage["name"] + ":",
            stage["status"],
        )

    print("Report:", result["report_path"])
    print("Production repair: DISABLED")

    if result["status"] == "ERROR":
        print("Reason:", result.get("error"))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
