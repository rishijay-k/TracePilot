import json

from datetime import datetime
from pathlib import Path

from .investigator import ROOT


RUN_DIR = ROOT / "logs" / "orchestration_runs"
MAX_REPORT_BYTES = 1_000_000


def read_orchestration_runs(folder=RUN_DIR):
    """Read historical workflow reports safely."""

    folder = Path(folder)

    if not folder.exists():
        return [], []

    if not folder.is_dir():
        return [], ["Orchestration location is not a folder"]

    reports = []
    warnings = []

    for path in sorted(folder.glob("FLOW-*.json")):
        try:
            if path.is_symlink():
                raise ValueError(
                    "Symbolic-link reports are not allowed"
                )

            if not path.is_file():
                continue

            if path.stat().st_size > MAX_REPORT_BYTES:
                raise ValueError("Report is too large")

            report = json.loads(
                path.read_text(encoding="utf-8")
            )

            if not isinstance(report, dict):
                raise ValueError("Invalid report format")

            if report.get("orchestration_id") != path.stem:
                raise ValueError("Workflow ID mismatch")

            if not isinstance(
                report.get("status"), str
            ):
                raise ValueError("Missing workflow status")

            if not isinstance(
                report.get("started_at_utc"), str
            ):
                raise ValueError("Missing start time")

            stages = report.get("stages")

            if not isinstance(stages, list):
                raise ValueError("Invalid stage collection")

            for stage in stages:
                if (
                    not isinstance(stage, dict)
                    or not isinstance(stage.get("name"), str)
                    or not isinstance(stage.get("status"), str)
                ):
                    raise ValueError("Invalid stage record")

            if not isinstance(
                report.get("production_execution_allowed"),
                bool
            ):
                raise ValueError("Missing execution safety flag")

            reports.append(report)

        except (
            OSError,
            UnicodeError,
            ValueError,
            TypeError
        ) as exc:
            warnings.append(f"{path.name}: {exc}")

    reports.sort(
        key=lambda report: report["started_at_utc"],
        reverse=True
    )

    return reports, warnings


def summarize_runs(reports):
    """Calculate workflow counts for the dashboard."""

    return {
        "total": len(reports),
        "healthy": sum(
            r["status"] == "HEALTHY"
            for r in reports
        ),
        "incident_validated": sum(
            r["status"] == "INCIDENT_VALIDATED"
            for r in reports
        ),
        "errors": sum(
            r["status"] == "ERROR"
            for r in reports
        )
    }


def stage_rows(report):
    """Convert workflow stages into readable table rows."""

    rows = []

    for number, stage in enumerate(
        report["stages"], start=1
    ):
        details = {
            key: value
            for key, value in stage.items()
            if key not in ("name", "status")
        }

        rows.append({
            "Step": number,
            "Stage": stage["name"],
            "Status": stage["status"],
            "Details": json.dumps(
                details,
                ensure_ascii=False,
                sort_keys=True
            ) if details else "-"
        })

    return rows


def workflow_duration_seconds(report):
    """Calculate total elapsed workflow time, if valid."""

    try:
        started = datetime.fromisoformat(
            report["started_at_utc"].replace(
                "Z", "+00:00"
            )
        )

        finished = datetime.fromisoformat(
            report["finished_at_utc"].replace(
                "Z", "+00:00"
            )
        )

        if (
            started.tzinfo is None
            or finished.tzinfo is None
        ):
            return None

        duration = (finished - started).total_seconds()

        if duration < 0:
            return None

        return round(duration, 3)

    except (KeyError, TypeError, ValueError):
        return None
