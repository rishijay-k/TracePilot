import json
import subprocess
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from src.tracepilot import langgraph_bridge as bridge


class TestLangGraphBridge(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        for name in (
            "data/raw",
            "logs/orchestration_runs",
            "logs/incidents",
            "logs/agent_reviews",
            "logs/langgraph_integrations",
        ):
            (self.root / name).mkdir(parents=True)

        self.source = (
            self.root / "data/raw/orders_broken.csv"
        )

        self.source.write_text(
            "order_id,customer_key,amount\n"
            "O001,C001,100.00\n",
            encoding="utf-8"
        )

        self.flow = {
            "orchestration_id": "FLOW-TEST",
            "status": "INCIDENT_VALIDATED",
            "incident_id": "INC-TEST",
            "pipeline_run_id": "RUN-TEST",
            "source_file": "orders_broken.csv",
            "production_execution_allowed": False,
        }

        self.runs = (
            self.root / "logs/orchestration_runs"
        )
        self.incidents = (
            self.root / "logs/incidents"
        )
        self.reviews = (
            self.root / "logs/agent_reviews"
        )
        self.outputs = (
            self.root / "logs/langgraph_integrations"
        )
        self.monitor = (
            self.root / "logs/pipeline_runs.jsonl"
        )

        (self.runs / "FLOW-TEST.json").write_text(
            json.dumps(self.flow)
        )

        (self.incidents / "INC-TEST.json").write_text(
            json.dumps({
                "incident_id": "INC-TEST",
                "pipeline_run_id": "RUN-TEST",
            })
        )

        self.monitor.write_text(
            json.dumps({"run_id": "RUN-TEST"}) + "\n"
        )

        self.options = {
            "root": self.root,
            "run_dir": self.runs,
            "incident_dir": self.incidents,
            "review_dir": self.reviews,
            "output_dir": self.outputs,
            "monitor_log": self.monitor,
        }

    def mock_agent(self, incident_id="INC-TEST"):
        def invoke(*args, **kwargs):
            report = {
                "incident": {
                    "incident_id": incident_id
                },
                "use_ai": True,
                "approved": False,
                "repaired": False,
            }

            (self.reviews / "REVIEW-TEST.json").write_text(
                json.dumps(report)
            )

            return subprocess.CompletedProcess(
                args[0], 0, "", ""
            )

        return invoke

    def test_matching_ai_review(self):
        before = self.source.read_bytes()

        with patch.object(
            bridge.subprocess,
            "run",
            side_effect=self.mock_agent(),
        ):
            result = bridge.integrate(**self.options)

        self.assertEqual(
            result["status"], "AI_REVIEWED"
        )
        self.assertTrue(
            result["source_unchanged"]
        )
        self.assertEqual(
            self.source.read_bytes(), before
        )
        self.assertFalse(
            result["production_execution_allowed"]
        )

    def test_wrong_incident_rejected(self):
        with patch.object(
            bridge.subprocess,
            "run",
            side_effect=self.mock_agent("INC-OTHER"),
        ):
            result = bridge.integrate(**self.options)

        self.assertEqual(result["status"], "ERROR")

    def test_newer_pipeline_run_rejected(self):
        self.monitor.write_text(
            json.dumps({"run_id": "RUN-NEW"}) + "\n"
        )

        with patch.object(
            bridge.subprocess, "run"
        ) as agent:
            result = bridge.integrate(**self.options)

        self.assertEqual(result["status"], "ERROR")
        agent.assert_not_called()

    def test_source_change_detected(self):
        def change_source(*args, **kwargs):
            self.source.write_text(
                "order_id,customer_key,amount\n"
                "O001,C001,999.00\n"
            )

            return subprocess.CompletedProcess(
                args[0], 0, "", ""
            )

        with patch.object(
            bridge.subprocess,
            "run",
            side_effect=change_source,
        ):
            result = bridge.integrate(**self.options)

        self.assertEqual(result["status"], "ERROR")
        self.assertFalse(
            result["source_unchanged"]
        )


if __name__ == "__main__":
    unittest.main()
