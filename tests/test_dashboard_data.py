import json
import tempfile
import unittest

from pathlib import Path

from src.tracepilot.dashboard_data import (
    read_pipeline_runs,
    read_json_reports
)


class TestDashboardData(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_reads_pipeline_runs(self):
        path = self.root / "runs.jsonl"

        path.write_text(
            json.dumps({"status": "PASSED"}) + "\n"
            + json.dumps({"status": "FAILED"}) + "\n"
        )

        runs, warnings = read_pipeline_runs(path)

        self.assertEqual(len(runs), 2)
        self.assertEqual(runs[0]["status"], "FAILED")
        self.assertEqual(warnings, [])

    def test_handles_corrupt_log(self):
        path = self.root / "runs.jsonl"

        path.write_text(
            json.dumps({"status": "PASSED"})
            + "\nINVALID JSON\n"
        )

        runs, warnings = read_pipeline_runs(path)

        self.assertEqual(len(runs), 1)
        self.assertEqual(len(warnings), 1)

    def test_reads_incident_report(self):
        folder = self.root / "incidents"
        folder.mkdir()

        (folder / "INC-TEST.json").write_text(
            json.dumps({
                "incident_id": "INC-TEST",
                "status": "OPEN"
            })
        )

        reports, warnings = read_json_reports(folder)

        self.assertEqual(len(reports), 1)
        self.assertEqual(
            reports[0]["incident_id"],
            "INC-TEST"
        )
        self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
