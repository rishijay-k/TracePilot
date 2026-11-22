import json
import tempfile
import unittest

from pathlib import Path

from src.tracepilot.incident_store import (
    import_incidents,
    list_incidents,
    list_review_events,
    start_review,
    record_demo_decision
)


class TestIncidentStore(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.db = self.root / "test.db"
        self.reports = self.root / "incidents"
        self.reports.mkdir()

        self.incident_id = "INC-TEST-001"

        report = {
            "incident_id": self.incident_id,
            "pipeline_run_id": "RUN-001",
            "severity": "HIGH",
            "issue_type": "SCHEMA_MISMATCH",
            "status": "OPEN"
        }

        (self.reports / "INC-TEST-001.json").write_text(
            json.dumps(report)
        )

    def test_import_incident(self):
        result = import_incidents(
            self.db, self.reports
        )

        self.assertEqual(result["imported"], 1)

        incidents = list_incidents(self.db)

        self.assertEqual(len(incidents), 1)
        self.assertEqual(
            incidents[0]["status"], "OPEN"
        )

    def test_no_duplicate_import(self):
        import_incidents(self.db, self.reports)

        second = import_incidents(
            self.db, self.reports
        )

        self.assertEqual(
            second["skipped_existing"], 1
        )

        self.assertEqual(
            len(list_incidents(self.db)), 1
        )

    def test_review_and_demo_decision(self):
        import_incidents(self.db, self.reports)

        start_review(
            self.incident_id,
            "Local Tester",
            self.db
        )

        record_demo_decision(
            self.incident_id,
            "Local Tester",
            "DEMO_APPROVED",
            "Confirmed for local demo only",
            self.db
        )

        incident = list_incidents(self.db)[0]

        self.assertEqual(
            incident["status"], "DEMO_APPROVED"
        )

        events = list_review_events(
            self.incident_id, self.db
        )

        self.assertEqual(len(events), 3)

        # Reimport must preserve the review state.
        import_incidents(self.db, self.reports)

        self.assertEqual(
            list_incidents(self.db)[0]["status"],
            "DEMO_APPROVED"
        )

    def test_cannot_approve_without_review(self):
        import_incidents(self.db, self.reports)

        with self.assertRaises(ValueError):
            record_demo_decision(
                self.incident_id,
                "Local Tester",
                "DEMO_APPROVED",
                "Attempted approval without review",
                self.db
            )

        self.assertEqual(
            list_incidents(self.db)[0]["status"],
            "OPEN"
        )

        self.assertEqual(
            len(list_review_events(
                self.incident_id, self.db
            )),
            1
        )


if __name__ == "__main__":
    unittest.main()
