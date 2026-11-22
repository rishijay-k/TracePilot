# TracePilot demonstration walkthrough

**Audience:** engineering manager, recruiter, or data-platform team.  
**Duration:** approximately 8–12 minutes, depending on local model response time.  
**Scope:** a controlled demonstration using synthetic orders only.

## Before the meeting

1. Ensure the repository and Python virtual environment are available.
2. Start Ollama and verify **gemma3:4b** is installed.
3. Confirm the dashboard opens locally.
4. Ensure no real customer data, API keys, or private personal content will be screen-shared.
5. Prepare the generated **orders_broken.csv** and **orders_healthy.csv** files.
6. Run the test suite before the demo; do not present an unverified CI count as a live test result.

~~~bash
cd ~/Projects/TracePilot
source .venv/bin/activate
python -m src.tracepilot.demo_setup
python -m unittest discover -s tests -q
ollama list
~~~

## The business problem (about 30 seconds)

"One upstream team renamed a field, but the downstream data pipeline still expects the original column. Instead of blindly modifying data, TracePilot records the failure, gathers evidence, suggests a possible cause, and validates a bounded repair preview. The engineer remains in control."

The included dataset has a single controlled mismatch: **customer_key** replaces **customer_id**.

## Demonstration sequence

### 1. Show the input and the expected contract

~~~bash
head -n 4 data/raw/orders_broken.csv
~~~

The CSV is synthetic. Explain that the pipeline expects **order_id, customer_id, amount**, but receives **order_id, customer_key, amount**.

### 2. Run the pipeline

~~~bash
python -m src.tracepilot.orchestrator --source orders_broken.csv
~~~

Point out:

- **monitor: FAILED** — expected for the broken dataset.
- **investigation: COMPLETED** — a linked incident report was produced.
- **incident_storage: COMPLETED** — the incident was imported into SQLite.
- **repair_preview: DRY_RUN_PASSED** — the allowlisted proposal passed in-memory checks.
- **Production repair: DISABLED** — the original dataset was not repaired.

**INCIDENT_VALIDATED** means the pipeline issue was investigated and a simulation passed; it does *not* mean the source data is healthy.

### 3. Show the Streamlit dashboard

~~~bash
streamlit run dashboard.py
~~~

Use the six navigation views:

| View | What to explain |
|---|---|
| Overview | Recorded run counts are historical, not live service health |
| Incidents | Evidence and hypothesis are distinct from a proven root cause |
| AI Investigations | Structured diagnosis, recommendation, uncertainty |
| Review Queue | Human demo decisions and SQLite review events |
| Repair Previews | Proposed schema mapping and revalidation without changes |
| Orchestration Runs | Workflow ID, stages, statuses, and report history |

The dashboard does not provide production repair authority.

### 4. Start a fresh local AI investigation

Return to Terminal. Running the orchestrator again immediately before the bridge avoids stale associations.

~~~bash
python -m src.tracepilot.orchestrator --source orders_broken.csv
python -m src.tracepilot.langgraph_bridge
~~~

Highlight **AI_REVIEWED**, **ollama**, **gemma3:4b**, **Source unchanged: True**, and **Production repair: DISABLED**. The model's diagnosis is a hypothesis and may vary between runs. Do not claim that AI has proven the upstream rename without separate source-system evidence.

### 5. Show recovery guidance

~~~bash
python -m src.tracepilot.recovery_check
~~~

A successful latest integration yields **NO_ACTION**. Explain that failure classifications provide instructions to a human operator; no automatic retry or repair occurs.

### 6. Show source integrity

~~~bash
shasum -a 256 data/raw/orders_broken.csv
~~~

You can compute the checksum before and after the AI step to independently demonstrate source preservation. Compare the two values; do not assume a report flag alone is conclusive.

### 7. Show automation quality

Open the latest passing [GitHub CI run](https://github.com/rishijay-k/TracePilot/actions) using an account authorized to view this private repository. At the documented checkpoint, CI ran **66 automated tests** on Python 3.14, including source-integrity, unsafe-action, and provider-routing cases.

## Suggested closing statement

"TracePilot demonstrates a reliability workflow: identify a broken data contract, preserve evidence, route an investigation through a constrained AI assistant, validate only an allowlisted in-memory fix, and record the decision path. It deliberately stops short of executing production changes."

## What not to claim

Do not describe TracePilot as:

- An enterprise production service already deployed to real pipelines.
- A self-healing system that automatically repairs datasets.
- A verified root-cause engine for arbitrary incidents.
- An authenticated multi-user incident management product.
- A comprehensive security sandbox or tamper-proof audit service.
- A live streaming monitor or a cloud-scale lakehouse integration.

## Demo acceptance criteria

- All tests pass.
- Broken-source orchestration reports **INCIDENT_VALIDATED**.
- The repair preview reports **DRY_RUN_PASSED**.
- The local AI bridge reports **AI_REVIEWED**.
- The post-run source checksum matches the pre-run checksum.
- The recovery checker reports **NO_ACTION** for the latest successful review.
- Production repair remains **DISABLED** throughout.

If any criterion fails, report the failure accurately and use [Operations](OPERATIONS.md) to diagnose it rather than making the demonstration appear successful.
