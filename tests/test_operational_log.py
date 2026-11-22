import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from src.tracepilot.operational_log import (
    classify_error,
    record_workflow_event,
)
from src.tracepilot import orchestrator


class TestOperationalLog(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.log = self.root / "events.jsonl"

    def test_success_event(self):
        event = record_workflow_event(
            self.log,
            "FLOW-test-001",
            "HEALTHY",
        )

        self.assertEqual(
            event["status"],
            "HEALTHY",
        )

        self.assertFalse(
            event["production_execution_allowed"]
        )

        self.assertIsNone(event["error_code"])

    def test_sensitive_error_is_not_logged(self):
        secret = "password=NEVER_LOG_THIS"

        record_workflow_event(
            self.log,
            "FLOW-test-002",
            "ERROR",
            error="PermissionError: " + secret,
        )

        content = self.log.read_text(
            encoding="utf-8"
        )

        self.assertNotIn(secret, content)
        self.assertIn("ACCESS_DENIED", content)

    def test_invalid_values_rejected(self):
        with self.assertRaises(ValueError):
            record_workflow_event(
                self.log,
                "../unsafe",
                "HEALTHY",
            )

        with self.assertRaises(ValueError):
            record_workflow_event(
                self.log,
                "FLOW-test-003",
                "PRODUCTION_REPAIRED",
            )

    def test_multiple_events_are_preserved(self):
        for index in range(2):
            record_workflow_event(
                self.log,
                f"FLOW-test-{index}",
                "HEALTHY",
            )

        lines = self.log.read_text(
            encoding="utf-8"
        ).splitlines()

        self.assertEqual(len(lines), 2)

        for line in lines:
            json.loads(line)

    def test_symlink_log_is_rejected(self):
        target = self.root / "target.jsonl"
        target.write_text(
            "ORIGINAL",
            encoding="utf-8",
        )

        self.log.symlink_to(target)

        with self.assertRaises(OSError):
            record_workflow_event(
                self.log,
                "FLOW-test-004",
                "HEALTHY",
            )

        self.assertEqual(
            target.read_text(encoding="utf-8"),
            "ORIGINAL",
        )

    def test_orchestrator_writes_final_event(self):
        raw = self.root / "raw"
        raw.mkdir()

        source = raw / "orders_healthy.csv"
        source.write_text(
            "order_id,customer_id,amount\n"
            "ORD-001,C101,150.00\n",
            encoding="utf-8",
        )

        monitor_log = (
            self.root / "pipeline_runs.jsonl"
        )

        run_dir = self.root / "runs"

        def fake_monitor(file_path):
            monitor_log.write_text(
                json.dumps({
                    "run_id": "RUN-TEST",
                    "status": "PASSED",
                    "file": str(file_path),
                }) + "\n",
                encoding="utf-8",
            )
            return 0

        with patch.object(
            orchestrator,
            "check_pipeline",
            side_effect=fake_monitor,
        ):
            result = orchestrator.run_workflow(
                "orders_healthy.csv",
                raw_dir=raw,
                log_file=monitor_log,
                incident_dir=self.root / "incidents",
                preview_dir=self.root / "previews",
                run_dir=run_dir,
            )

        self.assertEqual(
            result["status"],
            "HEALTHY",
        )

        event_file = (
            run_dir / "workflow_events.jsonl"
        )

        self.assertTrue(event_file.is_file())

        event = json.loads(
            event_file.read_text(
                encoding="utf-8"
            ).splitlines()[-1]
        )

        self.assertEqual(
            event["workflow_id"],
            result["orchestration_id"],
        )

        self.assertEqual(
            event["status"],
            "HEALTHY",
        )


if __name__ == "__main__":
    unittest.main()
