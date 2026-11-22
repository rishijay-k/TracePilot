# Operations and troubleshooting

TracePilot is a **local prototype**. The orchestrator, LangGraph bridge, and recovery checker are separate commands. There is no unattended scheduler, production repair worker, or alerting system.

## Normal sequence

```bash
cd ~/Projects/TracePilot
source .venv/bin/activate
python -m src.tracepilot.demo_setup
python -m src.tracepilot.orchestrator --source orders_broken.csv
python -m src.tracepilot.langgraph_bridge
python -m src.tracepilot.recovery_check
```

Keep Ollama running with **gemma3:4b** installed when running the bridge. Run the orchestrator immediately before the bridge to avoid stale incident links.

## Local report locations

| Evidence | Location |
|---|---|
| Pipeline runs | logs/pipeline_runs.jsonl |
| Incidents | logs/incidents/ |
| Workflow reports | logs/orchestration_runs/FLOW-*.json |
| Sanitized events | logs/orchestration_runs/workflow_events.jsonl |
| Agent reviews | logs/agent_reviews/ |
| AI integration reports | logs/langgraph_integrations/ |
| Repair previews | logs/repair_previews/ |
| Demo SQLite database | data/tracepilot.db |

These files can be changed by local users with sufficient access. They are not tamper-resistant records. Do not share raw incident logs containing sensitive data.

## Recovery codes

| Code | Manual response |
|---|---|
| NO_ACTION | Review completed; no retry required |
| AI_UNAVAILABLE | Start Ollama; verify the model; create a new workflow |
| AI_TIMEOUT | Check hardware/model, then investigate before a manual retry |
| STALE_WORKFLOW | Run the broken-source orchestrator immediately before AI |
| SOURCE_CHANGED | Stop and inspect source-file integrity |
| INTEGRATION_BUSY | Check for a concurrent process and lock |
| REVIEW_INVALID | Inspect incident/review linkage |
| INVESTIGATE_FAILURE | Inspect error report privately and determine cause |

The recovery checker offers guidance only, and never retries, approves, or repairs anything.

## Verification

```bash
python -m unittest discover -s tests -v
python -m compileall -q src tests dashboard.py
git status --short
```

The GitHub Actions workflow runs these tests on a Python 3.14 Linux runner. It does **not** execute a real Ollama inference request. The verified historical CI checkpoint contained **66 passing tests**.

## Troubleshooting

- **Missing CSV** — Run `python -m src.tracepilot.demo_setup`. Existing CSVs with those names are preserved.
- **Stale latest incident** — Run the broken-source orchestrator immediately before the bridge.
- **Ollama connection failure** — Check `ollama list` and the local service before creating another workflow.
- **Dashboard not updating** — Refresh Streamlit and inspect local JSON logs.
- **Port already occupied** — Run `streamlit run dashboard.py --server.port 8502`.
- **CI failing** — Inspect the failed Actions job; distinguish dependency/environment problems from product logic failures.

## Operational limitations

There is no production supervisor, centralized metrics, log rotation, distributed locking, tamper-evident audit, backup automation, authenticated approval, or SLO alerting. File locks and source hashes offer bounded local safety checks, not a complete process sandbox. Local logs, historical Git clones, and any revoked credential material should be handled privately.

See [Architecture](ARCHITECTURE.md), [Security](SECURITY.md), and [Getting Started](GETTING_STARTED.md).