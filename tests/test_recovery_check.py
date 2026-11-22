import json
import tempfile
import unittest

from pathlib import Path

from src.tracepilot.recovery_check import (
    inspect_report,
    inspect_latest,
)


class TestRecoveryCheck(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.report = self.root / "AI-TEST.json"

    def write_report(
        self,
        status="ERROR",
        error="RuntimeError: failed",
        unchanged=True,
        production=False,
    ):
        self.report.write_text(
            json.dumps({
                "integration_id": "AI-TEST",
                "status": status,
                "error": error,
                "source_unchanged": unchanged,
                "production_execution_allowed": production,
            }),
            encoding="utf-8",
        )

    def test_success_needs_no_recovery(self):
        self.write_report(status="AI_REVIEWED")

        result = inspect_report(self.report)

        self.assertEqual(
            result["recovery_code"],
            "NO_ACTION",
        )

        self.assertFalse(
            result["automatic_retry_allowed"]
        )

    def test_ollama_failure_is_classified(self):
        self.write_report(
            error=(
                "RuntimeError: Local Ollama request failed. "
                "secret=DO_NOT_DISCLOSE"
            )
        )

        result = inspect_report(self.report)

        self.assertEqual(
            result["recovery_code"],
            "AI_UNAVAILABLE",
        )

        self.assertNotIn(
            "DO_NOT_DISCLOSE",
            json.dumps(result),
        )

    def test_stale_workflow_requires_refresh(self):
        self.write_report(
            error="ValueError: A newer pipeline run exists"
        )

        result = inspect_report(self.report)

        self.assertEqual(
            result["recovery_code"],
            "STALE_WORKFLOW",
        )

    def test_changed_source_requires_manual_review(self):
        self.write_report(unchanged=False)

        result = inspect_report(self.report)

        self.assertEqual(
            result["recovery_code"],
            "SOURCE_CHANGED",
        )

        self.assertFalse(
            result["production_execution_allowed"]
        )

    def test_symlink_report_rejected(self):
        target = self.root / "target.json"
        target.write_text("{}")

        self.report.symlink_to(target)

        with self.assertRaises(ValueError):
            inspect_report(self.report)

    def test_unsafe_execution_flag_rejected(self):
        self.write_report(production=True)

        with self.assertRaises(ValueError):
            inspect_report(self.report)

    def test_latest_report_and_corrupt_json(self):
        self.write_report(status="AI_REVIEWED")

        self.assertEqual(
            inspect_latest(self.root)["recovery_code"],
            "NO_ACTION",
        )

        self.report.write_text(
            "{invalid-json",
            encoding="utf-8",
        )

        with self.assertRaises(json.JSONDecodeError):
            inspect_report(self.report)


if __name__ == "__main__":
    unittest.main()
