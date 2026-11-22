import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from src.tracepilot import orchestrator as o


class TestOrchestrator(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.raw = self.root / "raw"
        self.incidents = self.root / "incidents"
        self.previews = self.root / "previews"
        self.runs = self.root / "runs"
        self.monitor_log = self.root / "pipeline_runs.jsonl"

        for folder in (
            self.raw,
            self.incidents,
            self.previews,
            self.runs,
        ):
            folder.mkdir()

        self.broken = self.raw / "orders_broken.csv"
        self.broken.write_text(
            "order_id,customer_key,amount\n"
            "O001,C001,100.00\n"
            "O002,C002,200.00\n",
            encoding="utf-8",
        )

        self.healthy = self.raw / "orders_healthy.csv"
        self.healthy.write_text(
            "order_id,customer_id,amount\n"
            "O001,C001,100.00\n",
            encoding="utf-8",
        )

        self.options = {
            "raw_dir": self.raw,
            "log_file": self.monitor_log,
            "incident_dir": self.incidents,
            "preview_dir": self.previews,
            "run_dir": self.runs,
        }

    def write_monitor(self, status, source):
        self.monitor_log.write_text(
            json.dumps({
                "run_id": "RUN-TEST",
                "status": status,
                "file": str(source),
            }) + "\n",
            encoding="utf-8",
        )

    def write_incident(self, run_id="RUN-TEST"):
        incident = {
            "incident_id": "INC-TEST",
            "pipeline_run_id": run_id,
            "source_file": str(self.broken),
            "issue_type": "SCHEMA_MISMATCH",
            "evidence": {
                "missing_columns": ["customer_id"],
                "unexpected_columns": ["customer_key"],
            },
        }

        path = self.incidents / "INC-TEST.json"
        path.write_text(
            json.dumps(incident),
            encoding="utf-8",
        )

    def test_healthy_workflow(self):
        def monitor(source):
            self.write_monitor("PASSED", source)

        with (
            patch.object(o, "check_pipeline",
                         side_effect=monitor),
            patch.object(o, "investigate") as investigator,
        ):
            result = o.run_workflow(
                "orders_healthy.csv",
                **self.options,
            )

        self.assertEqual(result["status"], "HEALTHY")
        self.assertIsNone(result["incident_id"])
        investigator.assert_not_called()

    def test_failed_pipeline_gets_safe_preview(self):
        before = self.broken.read_bytes()

        def monitor(source):
            self.write_monitor("FAILED", source)

        with (
            patch.object(o, "check_pipeline",
                         side_effect=monitor),
            patch.object(
                o, "investigate",
                side_effect=self.write_incident,
            ),
            patch.object(o, "import_incidents"),
            patch.object(
                o, "list_incidents",
                return_value=[{
                    "incident_id": "INC-TEST"
                }],
            ),
        ):
            result = o.run_workflow(
                "orders_broken.csv",
                **self.options,
            )

        self.assertEqual(
            result["status"],
            "INCIDENT_VALIDATED",
        )

        self.assertFalse(
            result["production_execution_allowed"]
        )

        self.assertEqual(
            before,
            self.broken.read_bytes(),
        )

        self.assertEqual(
            len(list(self.previews.glob("PLAN-*.json"))),
            1,
        )

    def test_stale_incident_is_rejected(self):
        def monitor(source):
            self.write_monitor("FAILED", source)

        def wrong_incident():
            self.write_incident("RUN-OLD")

        with (
            patch.object(o, "check_pipeline",
                         side_effect=monitor),
            patch.object(
                o, "investigate",
                side_effect=wrong_incident,
            ),
        ):
            result = o.run_workflow(
                "orders_broken.csv",
                **self.options,
            )

        self.assertEqual(result["status"], "ERROR")
        self.assertFalse(
            list(self.previews.glob("PLAN-*.json"))
        )

    def test_invalid_source_is_rejected(self):
        with patch.object(o, "check_pipeline") as monitor:
            result = o.run_workflow(
                "../outside.csv",
                **self.options,
            )

        self.assertEqual(result["status"], "ERROR")
        monitor.assert_not_called()


if __name__ == "__main__":
    unittest.main()
