"""Read-only operational recovery guidance."""

import json

from pathlib import Path

from .investigator import ROOT


REPORT_DIR = ROOT / "logs" / "langgraph_integrations"

ACTIONS = {
    "NO_ACTION": "Investigation completed. No retry needed.",
    "SOURCE_CHANGED": (
        "Stop. Inspect the original CSV and investigate "
        "the unexpected data change manually."
    ),
    "STALE_WORKFLOW": (
        "Create a fresh orchestration workflow before "
        "starting another AI investigation."
    ),
    "AI_TIMEOUT": (
        "Check local AI performance and model availability. "
        "Do not retry an old workflow automatically."
    ),
    "AI_UNAVAILABLE": (
        "Check the Ollama service and installed model. "
        "After restoring service, create a fresh workflow."
    ),
    "INTEGRATION_BUSY": (
        "Check whether another integration is still running."
    ),
    "REVIEW_INVALID": (
        "Inspect incident and review linkage before "
        "starting another investigation."
    ),
    "INVESTIGATE_FAILURE": (
        "Inspect the local failure report securely. "
        "Manual investigation is required."
    ),
}


def classify_failure(error):
    value = str(error or "").lower()

    if "source changed" in value:
        return "SOURCE_CHANGED"

    if (
        "newer pipeline run" in value
        or "not the latest" in value
        or "not incident_validated" in value
    ):
        return "STALE_WORKFLOW"

    if "timeoutexpired" in value or "timed out" in value:
        return "AI_TIMEOUT"

    if (
        "local ollama request failed" in value
        or "connection refused" in value
    ):
        return "AI_UNAVAILABLE"

    if "blockingioerror" in value or "lock" in value:
        return "INTEGRATION_BUSY"

    if "review" in value or "incident" in value:
        return "REVIEW_INVALID"

    return "INVESTIGATE_FAILURE"


def inspect_report(path):
    path = Path(path)

    if path.is_symlink() or not path.is_file():
        raise ValueError("Unsafe or missing report file")

    report = json.loads(
        path.read_text(encoding="utf-8")
    )

    if not isinstance(report, dict):
        raise ValueError("Invalid report structure")

    if report.get("integration_id") != path.stem:
        raise ValueError("Integration report ID mismatch")

    if report.get("production_execution_allowed") is not False:
        raise ValueError("Unsafe execution flag in report")

    status = report.get("status")

    if status not in {"AI_REVIEWED", "ERROR"}:
        raise ValueError("Unknown or unfinished integration status")

    source_unchanged = report.get("source_unchanged")

    if status == "AI_REVIEWED":
        if source_unchanged is not True:
            raise ValueError(
                "Successful review has no source integrity proof"
            )

        code = "NO_ACTION"

    elif source_unchanged is False:
        code = "SOURCE_CHANGED"

    else:
        code = classify_failure(report.get("error"))

    return {
        "integration_id": report["integration_id"],
        "status": status,
        "recovery_code": code,
        "recommended_action": ACTIONS[code],
        "automatic_retry_allowed": False,
        "production_execution_allowed": False,
    }


def inspect_latest(report_dir=REPORT_DIR):
    directory = Path(report_dir)
    paths = list(directory.glob("AI-*.json"))

    if not paths:
        raise FileNotFoundError(
            "No integration reports found"
        )

    latest = max(
        paths,
        key=lambda path: path.lstat().st_mtime_ns,
    )

    return inspect_report(latest)


def main():
    result = inspect_latest()

    print("\nTracePilot Recovery Check")
    print("-------------------------")
    print("Integration:", result["integration_id"])
    print("Status:", result["status"])
    print("Recovery code:", result["recovery_code"])
    print("Action:", result["recommended_action"])
    print("Automatic retry: DISABLED")
    print("Production repair: DISABLED")


if __name__ == "__main__":
    main()
