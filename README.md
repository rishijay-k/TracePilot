# TracePilot

**AI-assisted incident intelligence for data pipelines**

TracePilot is a local-first data engineering prototype that detects failing CSV pipelines, records evidence, investigates likely causes, generates **in-memory repair previews**, and presents the results in a six-view Streamlit dashboard. A LangGraph workflow can consult a local Ollama model for structured incident analysis. **TracePilot does not execute production repairs.**

> **Project status:** Functional local prototype. Automated CI: **66 passing tests** at the documented release checkpoint. Human review is demonstrative, not production authorization.

## Why this exists

A small upstream schema change can stop a downstream pipeline, delay reporting, and leave engineers piecing together logs. TracePilot demonstrates a controlled investigation workflow that separates **observation, hypothesis, simulation, and human review** instead of letting an AI model modify live data.

The included synthetic incident illustrates a column named **customer_id** that appears as **customer_key** in a new source file. TracePilot can identify the mismatch and preview the allowlisted column rename, without changing the original file.

## How it works

~~~mermaid
flowchart LR
    A["Synthetic CSV source"] --> B["Pipeline monitor"]
    B --> C{"Validation"}
    C -->|PASS| H["Healthy run"]
    C -->|FAIL| D["Incident + evidence"]
    D --> E["SQLite incident register"]
    D --> F["Allowlisted repair plan"]
    F --> G["In-memory dry run"]
    D --> I["LangGraph + Ollama"]
    I --> J["Structured AI review"]
    E --> K["Streamlit dashboard"]
    G --> K
    J --> K
    K --> L["Demo human review"]
    L -. "No execution permission" .-> X["Production repair: disabled"]
~~~

**Implemented capabilities**

- CSV schema and basic data validation, with append-only pipeline run logs.
- Incident investigation with evidence and an explicitly unconfirmed root-cause hypothesis.
- Persistent SQLite incident register and demo-only review transitions.
- Deterministic, allowlisted repair **preview** with SHA-256 source checks and in-memory validation.
- Workflow reports, stage-level outcomes, sanitized operational event logs, and operator-guided recovery classifications.
- LangGraph decision workflow; local Ollama inference with a structured Pydantic response contract.
- Six Streamlit views: Overview, Incidents, AI Investigations, Review Queue, Repair Previews, and Orchestration Runs.
- GitHub Actions CI on Python 3.14 with 66 passing automated tests.

## Quick start

Requirements: Python **3.14**, Git, and an accessible terminal. Ollama is needed only for the live local-AI step. The repository is currently private, so cloning requires authorized GitHub access.

~~~bash
gh repo clone rishijay-k/TracePilot
cd TracePilot
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-ci.txt

python -m src.tracepilot.demo_setup
python -m unittest discover -s tests -v
python -m src.tracepilot.orchestrator --source orders_broken.csv
~~~

The expected failed-source orchestration result is **INCIDENT_VALIDATED** with **repair_preview: DRY_RUN_PASSED**. A monitor result of **FAILED** is intentional for this demo; it is not an orchestrator error.

For local AI, start Ollama and ensure the **gemma3:4b** model is installed, then run:

~~~bash
ollama list
python -m src.tracepilot.orchestrator --source orders_broken.csv
python -m src.tracepilot.langgraph_bridge
python -m src.tracepilot.recovery_check
~~~

A successful local AI run reports **AI_REVIEWED**, **Source unchanged: True**, and **Production repair: DISABLED**. The recovery checker should report **NO_ACTION** for a successful most-recent integration.

Start the interface in a separate terminal:

~~~bash
cd TracePilot
source .venv/bin/activate
streamlit run dashboard.py
~~~

Open the local address printed by Streamlit (normally **http://localhost:8501**). For complete prerequisites and troubleshooting, see [Getting started](docs/GETTING_STARTED.md).

## Repository guide

| Location | Role |
|---|---|
| **src/tracepilot/monitor.py** | CSV validation and monitoring |
| **src/tracepilot/investigator.py** | Evidence-backed incident creation |
| **src/tracepilot/orchestrator.py** | Monitor → investigate → store → preview |
| **src/tracepilot/langgraph_bridge.py** | Explicitly linked AI review integration |
| **src/tracepilot/agent_workflow.py** | LangGraph state graph and human-review decision |
| **src/tracepilot/ollama_investigator.py** | Loopback-only Ollama structured-response client |
| **src/tracepilot/repair_planner.py** | Memory-only, allowlisted repair simulation |
| **src/tracepilot/incident_store.py** | SQLite incident states and audit events |
| **src/tracepilot/operational_log.py** | Sanitized JSONL workflow events |
| **src/tracepilot/recovery_check.py** | Read-only recovery recommendations |
| **src/tracepilot/demo_setup.py** | Synthetic CSV bootstrap without overwrites |
| **dashboard.py** | Streamlit user interface |
| **tests/** | Unit and integration tests |
| **.github/workflows/tracepilot-ci.yml** | CI on push and pull requests |

Runtime files under **logs/** and **data/**, and local **.env** files, are excluded from version control. Reproduce the input files with the demo setup command.

## Documentation

- [Install and run](docs/GETTING_STARTED.md) — first-time setup.
- [Architecture and data flow](docs/ARCHITECTURE.md) — components, links, and safeguards.
- [Demonstration walkthrough](docs/DEMO.md) — a controlled interview-ready demonstration.
- [Operations and troubleshooting](docs/OPERATIONS.md) — diagnostics and recovery.
- [Security and limitations](docs/SECURITY.md) — threat model, trust boundaries, and release blockers.
- [Interview explanation](docs/INTERVIEW.md) — honest technical overview and design trade-offs.

## Safety and scope

**No production repair engine exists in this prototype.** The AI response cannot approve or execute a repair; the repair plan is a bounded, in-memory simulation. SQLite review decisions are for demonstration only: operator labels are self-reported, not authenticated identities. Local reports and event logs are not tamper-resistant. Avoid real customer data until identity, authorization, isolation, observability, data governance, and independent security testing are designed and verified.

This repository is a **portfolio/learning prototype**, not a deployed production service, a real-time monitoring platform, or a general-purpose self-healing pipeline. See [Security and limitations](docs/SECURITY.md).
