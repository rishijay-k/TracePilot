import json
import sqlite3

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .investigator import ROOT


DB_PATH = ROOT / "data" / "tracepilot.db"
INCIDENT_DIR = ROOT / "logs" / "incidents"


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def connect(db_path=DB_PATH):
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        db_path, timeout=10
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")

    return connection


def init_db(db_path=DB_PATH):
    with closing(connect(db_path)) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS incidents (
                incident_id TEXT PRIMARY KEY,
                pipeline_run_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK (
                    status IN (
                        'OPEN',
                        'IN_REVIEW',
                        'DEMO_APPROVED',
                        'DEMO_REJECTED'
                    )
                ),
                severity TEXT NOT NULL,
                issue_type TEXT NOT NULL,
                source_json TEXT NOT NULL,
                created_at_utc TEXT NOT NULL,
                updated_at_utc TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS review_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id TEXT NOT NULL,
                action TEXT NOT NULL,
                actor_label TEXT NOT NULL,
                note TEXT NOT NULL,
                created_at_utc TEXT NOT NULL,

                FOREIGN KEY (incident_id)
                    REFERENCES incidents(incident_id)
            );
        """)


def import_incidents(
    db_path=DB_PATH,
    incident_dir=INCIDENT_DIR
):
    """Import JSON reports without overwriting existing decisions."""

    init_db(db_path)

    imported = 0
    skipped = 0
    errors = []

    for path in sorted(
        Path(incident_dir).glob("INC-*.json")
    ):
        try:
            incident = json.loads(
                path.read_text(encoding="utf-8")
            )

            required = [
                "incident_id",
                "pipeline_run_id",
                "issue_type"
            ]

            for field in required:
                value = incident.get(field)

                if not isinstance(value, str) or not value:
                    raise ValueError(
                        f"Missing or invalid {field}"
                    )

            timestamp = now_utc()

            with closing(connect(db_path)) as conn:
                with conn:
                    result = conn.execute(
                        """
                        INSERT OR IGNORE INTO incidents (
                            incident_id,
                            pipeline_run_id,
                            status,
                            severity,
                            issue_type,
                            source_json,
                            created_at_utc,
                            updated_at_utc
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            incident["incident_id"],
                            incident["pipeline_run_id"],
                            "OPEN",
                            str(
                                incident.get("severity", "UNKNOWN")
                            ),
                            incident["issue_type"],
                            json.dumps(incident),
                            timestamp,
                            timestamp
                        )
                    )

                    if result.rowcount == 1:
                        conn.execute(
                            """
                            INSERT INTO review_events (
                                incident_id,
                                action,
                                actor_label,
                                note,
                                created_at_utc
                            )
                            VALUES (?, ?, ?, ?, ?)
                            """,
                            (
                                incident["incident_id"],
                                "IMPORTED",
                                "SYSTEM",
                                "Imported from incident JSON",
                                timestamp
                            )
                        )
                        imported += 1

                    else:
                        skipped += 1

        except (
            OSError,
            ValueError,
            sqlite3.Error
        ) as exc:
            errors.append(f"{path.name}: {exc}")

    return {
        "imported": imported,
        "skipped_existing": skipped,
        "errors": errors
    }


def list_incidents(db_path=DB_PATH):
    init_db(db_path)

    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT
                incident_id,
                pipeline_run_id,
                status,
                severity,
                issue_type,
                created_at_utc,
                updated_at_utc
            FROM incidents
            ORDER BY created_at_utc DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def list_review_events(incident_id, db_path=DB_PATH):
    init_db(db_path)

    with closing(connect(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM review_events
            WHERE incident_id = ?
            ORDER BY event_id
            """,
            (incident_id,)
        ).fetchall()

        return [dict(row) for row in rows]


def change_status(
    incident_id,
    expected_status,
    new_status,
    actor_label,
    note,
    db_path=DB_PATH
):
    """Atomic transition with an audit event."""

    if not isinstance(actor_label, str):
        raise ValueError("Operator label is required")

    actor_label = actor_label.strip()

    if not actor_label or len(actor_label) > 80:
        raise ValueError("Invalid operator label")

    if not isinstance(note, str) or len(note.strip()) < 10:
        raise ValueError(
            "A reason of at least 10 characters is required"
        )

    init_db(db_path)
    timestamp = now_utc()

    with closing(connect(db_path)) as conn:
        with conn:
            result = conn.execute(
                """
                UPDATE incidents
                SET status = ?, updated_at_utc = ?
                WHERE incident_id = ? AND status = ?
                """,
                (
                    new_status,
                    timestamp,
                    incident_id,
                    expected_status
                )
            )

            if result.rowcount != 1:
                raise ValueError(
                    "Incident not found or invalid status transition"
                )

            conn.execute(
                """
                INSERT INTO review_events (
                    incident_id,
                    action,
                    actor_label,
                    note,
                    created_at_utc
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    incident_id,
                    new_status,
                    actor_label,
                    note.strip(),
                    timestamp
                )
            )


def start_review(incident_id, actor_label, db_path=DB_PATH):
    change_status(
        incident_id,
        "OPEN",
        "IN_REVIEW",
        actor_label,
        "Local demo review started",
        db_path
    )


def record_demo_decision(
    incident_id,
    actor_label,
    decision,
    reason,
    db_path=DB_PATH
):
    if decision not in (
        "DEMO_APPROVED",
        "DEMO_REJECTED"
    ):
        raise ValueError("Invalid demo review decision")

    change_status(
        incident_id,
        "IN_REVIEW",
        decision,
        actor_label,
        reason,
        db_path
    )


def main():
    result = import_incidents()
    incidents = list_incidents()

    print("TracePilot Incident Database")
    print("----------------------------")
    print("Imported:", result["imported"])
    print("Already present:", result["skipped_existing"])
    print("Import errors:", len(result["errors"]))
    print("Total incidents:", len(incidents))
    print("Database:", DB_PATH)

    for error in result["errors"]:
        print("ERROR:", error)


if __name__ == "__main__":
    main()
