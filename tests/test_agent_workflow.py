import unittest

from src.tracepilot.agent_workflow import (
    build_workflow
)


class TestAgentWorkflow(unittest.TestCase):

    def setUp(self):
        self.workflow = build_workflow()

        self.incident = {
            "incident_id": "INC-TEST",
            "evidence": {
                "missing_columns": ["customer_id"],
                "unexpected_columns": ["customer_key"],
                "monitor_errors": ["Missing customer_id"],
                "read_error": None
            }
        }

    def test_detects_possible_rename(self):
        result = self.workflow.invoke({
            "incident": self.incident
        })

        self.assertEqual(
            result["diagnosis"],
            "POSSIBLE_COLUMN_RENAME"
        )

    def test_never_approves_repair(self):
        result = self.workflow.invoke({
            "incident": self.incident
        })

        self.assertFalse(result["approved"])
        self.assertFalse(result["repaired"])

        self.assertEqual(
            result["decision"],
            "HUMAN_REVIEW_REQUIRED"
        )

    def test_missing_evidence(self):
        incident = {
            "evidence": {
                "missing_columns": [],
                "unexpected_columns": [],
                "monitor_errors": [],
                "read_error": None
            }
        }

        result = self.workflow.invoke({
            "incident": incident
        })

        self.assertEqual(
            result["decision"],
            "REQUEST_MORE_EVIDENCE"
        )


if __name__ == "__main__":
    unittest.main()
