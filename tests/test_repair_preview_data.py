import json
import tempfile
import unittest

from pathlib import Path

from src.tracepilot.repair_planner import (
    create_plan,
    dry_run,
)
from src.tracepilot.repair_preview_data import (
    read_previews,
    schema_comparison,
    revalidate_preview,
)


class TestRepairPreviewData(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.raw = self.root / "raw"
        self.raw.mkdir()

        self.previews = self.root / "previews"
        self.previews.mkdir()

        self.source = self.raw / "orders_broken.csv"

        self.source.write_text(
            "order_id,customer_key,amount\n"
            "O001,C001,100.00\n"
            "O002,C002,200.00\n",
            encoding="utf-8",
        )

        incident = {
            "incident_id": "INC-PREVIEW-TEST",
            "issue_type": "SCHEMA_MISMATCH",
            "source_file": str(self.source),
            "evidence": {
                "missing_columns": ["customer_id"],
                "unexpected_columns": ["customer_key"],
            },
        }

        self.plan = create_plan(incident, self.raw)
        self.validation = dry_run(self.plan, self.raw)

        self.report = {
            "plan": self.plan,
            "validation": self.validation,
        }

        self.path = self.previews / (
            self.plan["plan_id"] + ".json"
        )

        self.path.write_text(
            json.dumps(self.report),
            encoding="utf-8",
        )

    def test_reads_valid_preview(self):
        reports, warnings = read_previews(
            self.previews
        )

        self.assertEqual(len(reports), 1)
        self.assertEqual(warnings, [])

    def test_corrupt_json_is_skipped(self):
        (self.previews / "PLAN-corrupt.json").write_text(
            "{broken json",
            encoding="utf-8",
        )

        reports, warnings = read_previews(
            self.previews
        )

        self.assertEqual(len(reports), 1)
        self.assertEqual(len(warnings), 1)

    def test_mismatched_plan_id_rejected(self):
        wrong = self.previews / "PLAN-WRONG.json"
        wrong.write_text(
            json.dumps(self.report),
            encoding="utf-8",
        )

        reports, warnings = read_previews(
            self.previews
        )

        self.assertEqual(len(reports), 1)
        self.assertEqual(len(warnings), 1)

    def test_schema_comparison(self):
        rows = schema_comparison(self.report)

        renamed = [
            row for row in rows
            if row["Change"] == "Rename"
        ]

        self.assertEqual(len(renamed), 1)
        self.assertEqual(
            renamed[0]["Original column"],
            "customer_key",
        )
        self.assertEqual(
            renamed[0]["Proposed column"],
            "customer_id",
        )

    def test_revalidation_preserves_source(self):
        before = self.source.read_bytes()

        passed, result = revalidate_preview(
            self.report,
            self.raw,
        )

        self.assertTrue(passed)
        self.assertEqual(
            result["status"],
            "DRY_RUN_PASSED",
        )
        self.assertEqual(
            before,
            self.source.read_bytes(),
        )

    def test_changed_source_is_rejected(self):
        self.source.write_text(
            "order_id,customer_key,amount\n"
            "O001,C001,999.00\n",
            encoding="utf-8",
        )

        passed, reason = revalidate_preview(
            self.report,
            self.raw,
        )

        self.assertFalse(passed)
        self.assertIn("Source changed", reason)

    def test_modified_repair_action_rejected(self):
        self.report["plan"]["mapping"] = {
            "customer_key": "customer_email"
        }

        passed, reason = revalidate_preview(
            self.report,
            self.raw,
        )

        self.assertFalse(passed)
        self.assertIn("not allowlisted", reason)


if __name__ == "__main__":
    unittest.main()
