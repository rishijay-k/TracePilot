import json
import tempfile
import unittest
import uuid

from pathlib import Path
from src.tracepilot.investigator import investigate


class TestInvestigator(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.log = self.root / "runs.jsonl"
        self.incidents = self.root / "incidents"
        self.data = self.root / "orders.csv"

        self.data.write_text(
            "order_id,customer_key,amount\n"
            "1,C101,150\n"
        )

    def write_run(self, status):
        self.log.write_text(json.dumps({
            "run_id": str(uuid.uuid4()),
            "status": status,
            "file": str(self.data),
            "errors": ["Missing customer_id"]
            if status == "FAILED" else []
        }) + "\n")

    def test_schema_mismatch(self):
        self.write_run("FAILED")
        result = investigate(self.log, self.incidents)

        self.assertEqual(
            result["issue_type"],
            "SCHEMA_MISMATCH"
        )

    def test_approval_required(self):
        self.write_run("FAILED")
        result = investigate(self.log, self.incidents)

        self.assertTrue(result["approval_required"])
        self.assertFalse(result["repair_executed"])

    def test_healthy_pipeline(self):
        self.write_run("PASSED")
        result = investigate(self.log, self.incidents)

        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
