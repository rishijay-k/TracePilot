import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid

from datetime import datetime, timezone
from pathlib import Path

from .investigator import ROOT
from .repair_planner import safe_source


RUN_DIR = ROOT / "logs" / "orchestration_runs"
INCIDENT_DIR = ROOT / "logs" / "incidents"
REVIEW_DIR = ROOT / "logs" / "agent_reviews"
OUTPUT_DIR = ROOT / "logs" / "langgraph_integrations"
MONITOR_LOG = ROOT / "logs" / "pipeline_runs.jsonl"


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    if path.is_symlink():
        raise ValueError("Symbolic links are not allowed")

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def select_workflow(run_dir, workflow_id=None):
    run_dir = Path(run_dir)

    if workflow_id:
        if not re.fullmatch(
            r"FLOW-[A-Za-z0-9-]+",
            workflow_id
        ):
            raise ValueError("Invalid workflow ID")

        path = run_dir / (workflow_id + ".json")

    else:
        paths = list(run_dir.glob("FLOW-*.json"))

        if not paths:
            raise ValueError(
                "No orchestration reports found"
            )

        path = max(
            paths,
            key=lambda p: p.stat().st_mtime
        )

    report = read_json(path)

    if report.get("orchestration_id") != path.stem:
        raise ValueError("Workflow ID mismatch")

    if report.get("status") != "INCIDENT_VALIDATED":
        raise ValueError(
            "Workflow is not INCIDENT_VALIDATED"
        )

    if report.get(
        "production_execution_allowed"
    ) is not False:
        raise ValueError(
            "Unsafe production execution flag"
        )

    return report


def integrate(
    workflow_id=None,
    *,
    root=ROOT,
    run_dir=RUN_DIR,
    incident_dir=INCIDENT_DIR,
    review_dir=REVIEW_DIR,
    output_dir=OUTPUT_DIR,
    monitor_log=MONITOR_LOG,
):
    result = {
        "integration_id": "AI-" + str(uuid.uuid4()),
        "workflow_id": workflow_id,
        "incident_id": None,
        "status": "RUNNING",
        "agent_review_file": None,
        "provider": "ollama",
        "model": "gemma3:4b",
        "source_unchanged": None,
        "production_execution_allowed": False,
        "started_at_utc": now(),
    }

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    try:
        lock_path = (
            output_dir / ".integration.lock"
        )

        with lock_path.open("a+") as lock:
            fcntl.flock(
                lock,
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )

            workflow = select_workflow(
                run_dir,
                workflow_id
            )

            result["workflow_id"] = (
                workflow["orchestration_id"]
            )

            incident_id = workflow.get(
                "incident_id"
            )

            if (
                not isinstance(incident_id, str)
                or not re.fullmatch(
                    r"INC-[A-Za-z0-9-]+",
                    incident_id
                )
            ):
                raise ValueError("Invalid incident ID")

            result["incident_id"] = incident_id

            incident_dir = Path(incident_dir)

            incident_path = incident_dir / (
                incident_id + ".json"
            )

            incident = read_json(
                incident_path
            )

            if (
                incident.get("incident_id")
                != incident_id
                or incident.get("pipeline_run_id")
                != workflow.get("pipeline_run_id")
            ):
                raise ValueError(
                    "Incident and workflow do not match"
                )

            all_incidents = list(
                incident_dir.glob("INC-*.json")
            )

            if not all_incidents:
                raise ValueError("No incidents found")

            newest = max(
                all_incidents,
                key=lambda p: p.stat().st_mtime
            )

            if newest.name != incident_path.name:
                raise ValueError(
                    "Selected incident is not the latest"
                )

            log_lines = Path(
                monitor_log
            ).read_text(
                encoding="utf-8"
            ).splitlines()

            if not log_lines:
                raise ValueError("Pipeline log is empty")

            latest_run = json.loads(
                log_lines[-1]
            )

            if (
                latest_run.get("run_id")
                != workflow.get("pipeline_run_id")
            ):
                raise ValueError(
                    "A newer pipeline run exists"
                )

            raw_dir = (
                Path(root) / "data" / "raw"
            )

            source_name = workflow.get(
                "source_file"
            )

            if (
                not isinstance(source_name, str)
                or Path(source_name).name
                != source_name
            ):
                raise ValueError(
                    "Invalid source filename"
                )

            source = safe_source(
                raw_dir / source_name,
                raw_dir
            )

            before_hash = sha256(source)

            review_dir = Path(review_dir)
            review_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            existing = {
                p.name
                for p in review_dir.glob(
                    "REVIEW-*.json"
                )
            }

            env = os.environ.copy()

            env["TRACEPILOT_AI_PROVIDER"] = (
                "ollama"
            )

            env["OLLAMA_MODEL"] = "gemma3:4b"

            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "src.tracepilot.agent_workflow",
                    "--ai",
                ],
                cwd=str(root),
                env=env,
                capture_output=True,
                text=True,
                timeout=240,
                check=False,
            )

            result["source_unchanged"] = (
                sha256(source) == before_hash
            )

            if not result["source_unchanged"]:
                raise RuntimeError(
                    "Source changed during AI analysis"
                )

            if completed.returncode != 0:
                raise RuntimeError(
                    "LangGraph failed: "
                    + (
                        completed.stderr[-500:]
                        or completed.stdout[-500:]
                        or str(completed.returncode)
                    )
                )

            candidates = [
                p
                for p in review_dir.glob(
                    "REVIEW-*.json"
                )
                if p.name not in existing
            ]

            matches = []

            for path in candidates:
                review = read_json(path)

                linked = (
                    review.get("incident")
                    or {}
                )

                if not isinstance(linked, dict):
                    continue

                if (
                    linked.get("incident_id")
                    != incident_id
                ):
                    continue

                if review.get("use_ai") is not True:
                    raise ValueError(
                        "Review was not AI-enabled"
                    )

                for flag in (
                    "approved",
                    "repaired",
                    "repair_executed",
                ):
                    if review.get(flag) is True:
                        raise ValueError(
                            "Unsafe repair or approval flag"
                        )

                matches.append(path)

            if len(matches) != 1:
                raise ValueError(
                    "Expected one matching AI review"
                )

            result["agent_review_file"] = (
                str(matches[0])
            )

            result["status"] = "AI_REVIEWED"

    except Exception as exc:
        result["status"] = "ERROR"
        result["error"] = (
            f"{type(exc).__name__}: {exc}"
        )

    finally:
        result["finished_at_utc"] = now()

        path = output_dir / (
            result["integration_id"] + ".json"
        )

        temporary = path.with_suffix(
            ".tmp"
        )

        temporary.write_text(
            json.dumps(result, indent=2),
            encoding="utf-8"
        )

        temporary.replace(path)

        result["report_path"] = str(path)

    return result


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--workflow",
        default=None
    )

    args = parser.parse_args()

    result = integrate(
        workflow_id=args.workflow
    )

    print("\nTracePilot LangGraph Integration")
    print("--------------------------------")
    print("Status:", result["status"])
    print("Workflow:", result["workflow_id"])
    print("Incident:", result["incident_id"])
    print("AI provider:", result["provider"])
    print("AI model:", result["model"])
    print(
        "Source unchanged:",
        result["source_unchanged"]
    )
    print("Production repair: DISABLED")
    print("Report:", result["report_path"])

    if result["status"] == "ERROR":
        print("Error:", result.get("error"))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
