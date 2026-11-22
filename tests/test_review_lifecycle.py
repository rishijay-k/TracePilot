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


class TestReviewLifecycle(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.db = self.root / "test.db"
        self.reports = self.root / "incidents"
        self.reports.mkdir()

        self.incident_id = "INC-REVIEW-TEST"

        report = {
            "incident_id": self.incident_id,
            "pipeline_run_id": "RUN-TEST",
            "issue_type": "SCHEMA_MISMATCH",
            "severity": "HIGH"
        }

        (self.reports / "INC-REVIEW-TEST.json").write_text(
            json.dumps(report)
        )

        import_incidents(self.db, self.reports)

    def test_start_review_records_event(self):
        start_review(
            self.incident_id,
            "Test Operator",
            self.db
        )

        incident = list_incidents(self.db)[0]

        self.assertEqual(
            incident["status"],
            "IN_REVIEW"
        )

        events = list_review_events(
            self.incident_id, self.db
        )

        self.assertEqual(len(events), 2)
        self.assertEqual(
            events[-1]["action"],
            "IN_REVIEW"
        )

    def test_rejection_is_terminal(self):
        start_review(
            self.incident_id,
            "Test Operator",
            self.db
        )

        record_demo_decision(
            self.incident_id,
            "Test Operator",
            "DEMO_REJECTED",
            "Evidence is insufficient for acceptance",
            self.db
        )

        with self.assertRaises(ValueError):
            record_demo_decision(
                self.incident_id,
                "Test Operator",
                "DEMO_APPROVED",
                "Attempt to reverse the decision",
                self.db
            )

        self.assertEqual(
            list_incidents(self.db)[0]["status"],
            "DEMO_REJECTED"
        )

        self.assertEqual(
            len(list_review_events(
                self.incident_id, self.db
            )),
            3
        )

    def test_blank_operator_rejected(self):
        with self.assertRaises(ValueError):
            start_review(
                self.incident_id,
                "   ",
                self.db
            )

        self.assertEqual(
            list_incidents(self.db)[0]["status"],
            "OPEN"
        )

    def test_short_reason_rejected(self):
        start_review(
            self.incident_id,
            "Test Operator",
            self.db
        )

        with self.assertRaises(ValueError):
            record_demo_decision(
                self.incident_id,
                "Test Operator",
                "DEMO_APPROVED",
                "ok",
                self.db
            )

        self.assertEqual(
            list_incidents(self.db)[0]["status"],
            "IN_REVIEW"
        )


if __name__ == "__main__":
    unittest.main()
