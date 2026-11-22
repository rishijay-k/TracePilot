"""Structured, privacy-conscious workflow event logging."""

import fcntl
import json
import os
import re

from datetime import datetime, timezone
from pathlib import Path


VALID_STATUSES = {
    "HEALTHY",
    "INCIDENT_VALIDATED",
    "ERROR",
}

ERROR_CODES = {
    "FileNotFoundError": "FILE_NOT_FOUND",
    "PermissionError": "ACCESS_DENIED",
    "BlockingIOError": "WORKFLOW_LOCKED",
    "TimeoutError": "TIMEOUT",
    "TimeoutExpired": "TIMEOUT",
    "ValueError": "INVALID_INPUT",
    "JSONDecodeError": "INVALID_JSON",
    "KeyError": "MISSING_FIELD",
    "OSError": "IO_ERROR",
}


def classify_error(error):
    if not isinstance(error, str):
        return "UNCLASSIFIED_FAILURE"

    exception_name = error.partition(":")[0].strip()

    return ERROR_CODES.get(
        exception_name,
        "UNCLASSIFIED_FAILURE",
    )


def record_workflow_event(
    log_path,
    workflow_id,
    status,
    *,
    error=None,
):
    if (
        not isinstance(workflow_id, str)
        or not re.fullmatch(
            r"FLOW-[A-Za-z0-9-]+",
            workflow_id,
        )
    ):
        raise ValueError("Invalid workflow ID")

    if status not in VALID_STATUSES:
        raise ValueError("Invalid workflow status")

    event = {
        "schema_version": 1,
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "event_type": "WORKFLOW_FINISHED",
        "workflow_id": workflow_id,
        "status": status,
        "error_code": (
            classify_error(error)
            if status == "ERROR"
            else None
        ),
        "production_execution_allowed": False,
    }

    path = Path(log_path)
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    flags = (
        os.O_WRONLY
        | os.O_CREAT
        | os.O_APPEND
        | os.O_NOFOLLOW
    )

    fd = os.open(path, flags, 0o600)

    with os.fdopen(
        fd,
        "a",
        encoding="utf-8",
    ) as file:
        fcntl.flock(file, fcntl.LOCK_EX)

        file.write(
            json.dumps(event, separators=(",", ":"))
            + "\n"
        )

        file.flush()
        os.fsync(file.fileno())

    return event
