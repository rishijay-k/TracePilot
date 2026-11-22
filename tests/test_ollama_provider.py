import json
import os
import unittest

from unittest.mock import patch
from urllib.error import URLError

from src.tracepilot.ai_investigator import (
    AIReview,
    review_incident,
)


INCIDENT = {
    "issue_type": "SCHEMA_MISMATCH",
}

EVIDENCE = {
    "missing_columns": ["customer_id"],
    "unexpected_columns": ["customer_key"],
    "monitor_errors": ["Missing customer_id"],
    "read_error": None,
}


class TestOllamaProvider(unittest.TestCase):

    def test_uses_local_endpoint(self):
        fake_review = AIReview(
            diagnosis="POSSIBLE_COLUMN_RENAME",
            explanation="The schema may have changed.",
            supporting_evidence=["customer_id missing"],
            recommended_action="Verify upstream schema.",
            uncertainty="Rename not confirmed.",
        )

        body = json.dumps({
            "message": {
                "content": fake_review.model_dump_json()
            }
        }).encode("utf-8")

        environment = {
            "TRACEPILOT_AI_PROVIDER": "ollama",
            "OLLAMA_MODEL": "gemma3:4b",
        }

        with (
            patch.dict(os.environ, environment),
            patch(
                "src.tracepilot.ollama_investigator.build_opener"
            ) as builder,
            patch(
                "src.tracepilot.ai_investigator.OpenAI"
            ) as cloud_client,
        ):
            opener = builder.return_value
            response = (
                opener.open.return_value
                .__enter__.return_value
            )
            response.read.return_value = body

            review = review_incident(
                INCIDENT,
                EVIDENCE,
            )

            request = opener.open.call_args.args[0]

            self.assertEqual(
                request.full_url,
                "http://127.0.0.1:11434/api/chat",
            )

            self.assertEqual(
                review.diagnosis,
                "POSSIBLE_COLUMN_RENAME",
            )

            cloud_client.assert_not_called()

    def test_unreachable_ollama_fails_closed(self):
        with (
            patch.dict(os.environ, {
                "TRACEPILOT_AI_PROVIDER": "ollama",
                "OLLAMA_MODEL": "gemma3:4b",
            }),
            patch(
                "src.tracepilot.ollama_investigator.build_opener"
            ) as builder,
            patch(
                "src.tracepilot.ai_investigator.OpenAI"
            ) as cloud_client,
        ):
            builder.return_value.open.side_effect = (
                URLError("Connection refused")
            )

            with self.assertRaises(RuntimeError):
                review_incident(INCIDENT, EVIDENCE)

            cloud_client.assert_not_called()

    def test_unknown_provider_rejected(self):
        with patch.dict(os.environ, {
            "TRACEPILOT_AI_PROVIDER": "unknown",
        }):
            with self.assertRaises(ValueError):
                review_incident(INCIDENT, EVIDENCE)

    def test_invalid_model_rejected(self):
        with patch.dict(os.environ, {
            "TRACEPILOT_AI_PROVIDER": "ollama",
            "OLLAMA_MODEL": "invalid;command",
        }):
            with self.assertRaises(ValueError):
                review_incident(INCIDENT, EVIDENCE)


if __name__ == "__main__":
    unittest.main()
