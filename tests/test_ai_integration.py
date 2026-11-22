import unittest
from unittest.mock import patch

from src.tracepilot.agent_workflow import build_workflow
from src.tracepilot.ai_investigator import AIReview


class TestAIIntegration(unittest.TestCase):

    def setUp(self):
        self.workflow = build_workflow()

        self.incident = {
            "incident_id": "INC-TEST",
            "issue_type": "SCHEMA_MISMATCH",
            "evidence": {
                "missing_columns": ["customer_id"],
                "unexpected_columns": ["customer_key"],
                "monitor_errors": [
                    "Missing customer_id"
                ],
                "read_error": None
            }
        }

    def test_ai_investigation(self):
        fake_review = AIReview(
            diagnosis="POSSIBLE_COLUMN_RENAME",
            explanation=(
                "A column name may have changed."
            ),
            supporting_evidence=[
                "customer_id is missing",
                "customer_key is present"
            ],
            recommended_action=(
                "Verify the upstream schema."
            ),
            uncertainty=(
                "The rename is not confirmed."
            )
        )

        with patch(
            "src.tracepilot.ai_investigator.review_incident",
            return_value=fake_review
        ) as mocked:
            result = self.workflow.invoke({
                "incident": self.incident,
                "use_ai": True
            })

        mocked.assert_called_once()

        self.assertEqual(
            result["diagnosis"],
            "POSSIBLE_COLUMN_RENAME"
        )

        self.assertEqual(
            result["decision"],
            "HUMAN_REVIEW_REQUIRED"
        )

        self.assertFalse(result["approved"])
        self.assertFalse(result["repaired"])

    def test_insufficient_evidence(self):
        empty_incident = {
            "incident_id": "INC-EMPTY",
            "evidence": {
                "missing_columns": [],
                "unexpected_columns": [],
                "monitor_errors": [],
                "read_error": None
            }
        }

        with patch(
            "src.tracepilot.ai_investigator.review_incident"
        ) as mocked:
            result = self.workflow.invoke({
                "incident": empty_incident,
                "use_ai": True
            })

        mocked.assert_not_called()

        self.assertEqual(
            result["decision"],
            "REQUEST_MORE_EVIDENCE"
        )

        self.assertFalse(result["approved"])
        self.assertFalse(result["repaired"])


if __name__ == "__main__":
    unittest.main()
