import tempfile
import unittest

from pathlib import Path

from src.tracepilot.repair_planner import (
    create_plan,
    dry_run
)


class TestRepairPlanner(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.raw = self.root / "raw"
        self.raw.mkdir()

        self.source = self.raw / "orders_broken.csv"

        self.original = (
            "order_id,customer_key,amount\n"
            "ORD-001,C101,150.00\n"
            "ORD-002,C102,275.50\n"
        )

        self.source.write_text(
            self.original,
            encoding="utf-8"
        )

        self.incident = {
            "incident_id": "INC-TEST",
            "issue_type": "SCHEMA_MISMATCH",
            "source_file": str(self.source),
            "evidence": {
                "missing_columns": ["customer_id"],
                "unexpected_columns": ["customer_key"]
            }
        }

    def test_valid_dry_run(self):
        before = self.source.read_bytes()

        plan = create_plan(
            self.incident, self.raw
        )

        result = dry_run(plan, self.raw)

        self.assertEqual(
            result["status"],
            "DRY_RUN_PASSED"
        )

        self.assertEqual(
            result["records_checked"], 2
        )

        self.assertFalse(
            result["production_execution_allowed"]
        )

        self.assertEqual(
            before,
            self.source.read_bytes()
        )

    def test_changed_source_is_rejected(self):
        plan = create_plan(
            self.incident, self.raw
        )

        self.source.write_text(
            self.original + "ORD-003,C103,99.99\n"
        )

        with self.assertRaises(ValueError):
            dry_run(plan, self.raw)

    def test_invalid_evidence_is_rejected(self):
        self.incident["evidence"][
            "missing_columns"
        ] = ["product_id"]

        with self.assertRaises(ValueError):
            create_plan(
                self.incident, self.raw
            )

    def test_outside_folder_is_rejected(self):
        other = self.root / "outside.csv"

        other.write_text(
            self.original
        )

        self.incident["source_file"] = str(other)

        with self.assertRaises(ValueError):
            create_plan(
                self.incident, self.raw
            )

    def test_malformed_record_is_rejected(self):
        self.source.write_text(
            "order_id,customer_key,amount\n"
            "ORD-001,C101\n"
        )

        plan = create_plan(
            self.incident, self.raw
        )

        with self.assertRaises(ValueError):
            dry_run(plan, self.raw)


if __name__ == "__main__":
    unittest.main()
