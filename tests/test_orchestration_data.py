import json
import tempfile
import unittest

from pathlib import Path

from src.tracepilot.orchestration_data import (
    read_orchestration_runs,
    summarize_runs,
    stage_rows,
    workflow_duration_seconds
)


class TestOrchestrationData(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.folder = Path(self.temp.name)

        self.report = {
            "orchestration_id": "FLOW-TEST",
            "started_at_utc": "2026-11-22T01:00:00+00:00",
            "finished_at_utc": "2026-11-22T01:00:02+00:00",
            "source_file": "orders_broken.csv",
            "status": "INCIDENT_VALIDATED",
            "pipeline_run_id": "RUN-TEST",
            "incident_id": "INC-TEST",
            "repair_plan_id": "PLAN-TEST",
            "production_execution_allowed": False,
            "stages": [
                {
                    "name": "monitor",
                    "status": "FAILED"
                },
                {
                    "name": "investigation",
                    "status": "COMPLETED"
                },
                {
                    "name": "repair_preview",
                    "status": "DRY_RUN_PASSED"
                }
            ]
        }

        self.path = self.folder / "FLOW-TEST.json"

        self.path.write_text(
            json.dumps(self.report),
            encoding="utf-8"
        )

    def test_read_valid_report(self):
        reports, warnings = read_orchestration_runs(
            self.folder
        )

        self.assertEqual(len(reports), 1)
        self.assertEqual(warnings, [])

    def test_corrupt_report_is_skipped(self):
        (self.folder / "FLOW-BAD.json").write_text(
            "{broken json",
            encoding="utf-8"
        )

        reports, warnings = read_orchestration_runs(
            self.folder
        )

        self.assertEqual(len(reports), 1)
        self.assertEqual(len(warnings), 1)

    def test_mismatched_workflow_id_rejected(self):
        (self.folder / "FLOW-WRONG.json").write_text(
            json.dumps(self.report),
            encoding="utf-8"
        )

        reports, warnings = read_orchestration_runs(
            self.folder
        )

        self.assertEqual(len(reports), 1)
        self.assertEqual(len(warnings), 1)

    def test_summary_counts(self):
        stats = summarize_runs([
            self.report,
            {
                **self.report,
                "status": "HEALTHY"
            },
            {
                **self.report,
                "status": "ERROR"
            }
        ])

        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["healthy"], 1)
        self.assertEqual(stats["incident_validated"], 1)
        self.assertEqual(stats["errors"], 1)

    def test_stage_rows(self):
        rows = stage_rows(self.report)

        self.assertEqual(len(rows), 3)
        self.assertEqual(
            rows[0]["Stage"],
            "monitor"
        )
        self.assertEqual(
            rows[-1]["Status"],
            "DRY_RUN_PASSED"
        )

    def test_workflow_duration(self):
        self.assertEqual(
            workflow_duration_seconds(self.report),
            2.0
        )

        invalid = {
            **self.report,
            "finished_at_utc": "invalid"
        }

        self.assertIsNone(
            workflow_duration_seconds(invalid)
        )


if __name__ == "__main__":
    unittest.main()
