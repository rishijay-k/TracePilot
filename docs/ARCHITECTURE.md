# TracePilot architecture

## 1. System boundary

TracePilot is a **local Python application** that processes synthetic CSV files and saves reports on the local filesystem. It also keeps incident review status in SQLite. The Streamlit application reads those records and offers **demo-only review controls**. The AI path uses a separate LangGraph invocation that calls Ollama over a loopback HTTP endpoint.

No cloud deployment, production pipeline connector, privileged repair worker, or real user-authentication system is implemented.

## 2. Main architecture

~~~mermaid
flowchart TD
    S["data/raw/*.csv"] --> M["monitor.py\nvalidate CSV"]
    M --> ML["logs/pipeline_runs.jsonl"]
    ML --> INV["investigator.py\nincident + evidence"]
    INV --> IJ["logs/incidents/INC-*.json"]
    IJ --> DB["incident_store.py\nSQLite incidents + review_events"]
    IJ --> P["repair_planner.py\nallowlisted in-memory preview"]
    P --> PR["logs/repair_previews/PLAN-*.json"]
    M --> O["orchestrator.py\nFLOW report"]
    O --> F["logs/orchestration_runs/FLOW-*.json"]
    O --> OL["operational_log.py\nworkflow_events.jsonl"]
    F --> BR["langgraph_bridge.py\nlink + integrity checks"]
    IJ --> BR
    BR --> AG["agent_workflow.py\nLangGraph"]
    AG --> AI["ai_investigator.py\nstructured review"]
    AI --> L["ollama_investigator.py\n127.0.0.1:11434"]
    L --> LM["Ollama gemma3:4b"]
    AG --> AR["logs/agent_reviews/REVIEW-*.json"]
    BR --> IR["logs/langgraph_integrations/AI-*.json"]
    IR --> RC["recovery_check.py\nmanual guidance"]
    DB --> UI["dashboard.py\nStreamlit"]
    PR --> UI
    F --> UI
    AR --> UI
~~~

The graph above shows logical relationships: the orchestrator runs monitoring, investigation, persistence, and preview sequentially. **LangGraph is started separately** by the bridge; it is not an automatic stage inside every orchestration.

## 3. Primary pipeline sequence

~~~mermaid
sequenceDiagram
    actor Operator
    participant O as Orchestrator
    participant M as Monitor
    participant I as Investigator
    participant DB as SQLite
    participant P as Repair planner
    participant R as Local reports
    Operator->>O: Run for orders_broken.csv
    O->>M: Validate source
    M-->>O: FAILED + new run ID
    O->>I: Investigate latest failed run
    I-->>O: Linked incident and evidence
    O->>DB: Import incident
    O->>P: Create allowlisted plan
    P-->>O: Memory-only dry run
    O->>R: Write workflow report + event
    O-->>Operator: INCIDENT_VALIDATED
    Note over O,P: Source CSV not repaired
~~~

### Healthy and failed paths

- **Healthy** source: monitor reports **PASSED**, orchestration status is **HEALTHY**, and no incident or preview is needed.
- **Broken** source with the expected schema mismatch: monitor reports **FAILED**, incident is saved, SQLite import succeeds, preview passes, and orchestration status is **INCIDENT_VALIDATED**.
- **Unexpected error:** orchestration reports **ERROR**, with a final operational event when writing that event succeeds.

The monitor stops row-level validation if required columns are absent. Therefore **Rows checked: 0** is expected for the included schema-mismatch demonstration.

## 4. AI integration and trust boundary

~~~mermaid
sequenceDiagram
    actor Operator
    participant B as LangGraph bridge
    participant FS as Local incident/review files
    participant G as LangGraph workflow
    participant O as Ollama localhost
    Operator->>B: Start AI integration
    B->>FS: Validate latest workflow/incident/run
    B->>FS: Hash source CSV
    B->>G: Start agent subprocess --ai
    G->>O: Structured evidence request
    O-->>G: JSON investigation response
    G->>FS: Save agent review
    B->>FS: Validate linked review + hash
    B-->>Operator: AI_REVIEWED or ERROR
    Note over B,O: No repair authorization
~~~

The bridge requires a matching pipeline run and incident, rejects a stale latest-run association, records a source checksum before and after the AI subprocess, and checks that the agent review refers to the selected incident. It also insists that approval and repair flags are not true.

The local provider route uses **http://127.0.0.1:11434/api/chat** with a Pydantic JSON-schema response contract. The bridge currently sets **TRACEPILOT_AI_PROVIDER=ollama** and **OLLAMA_MODEL=gemma3:4b** for its subprocess. The separate agent command may choose another provider based on environment configuration; use the bridge for a local-Ollama demonstration.

The model provides a **hypothesis and supporting evidence**, not an independently proven root cause. Pipeline evidence should be treated as untrusted input.

## 5. Repair preview

The only implemented repair candidate is a **customer_key → customer_id** rename for the specified CSV schema. The planner:

1. Checks the incident type and expected evidence.
2. Restricts the input to a CSV within the permitted raw-data directory.
3. Validates file size, input columns, and SHA-256 content hash.
4. Simulates the rename **in memory**.
5. Checks nonempty required values, unique order IDs, and finite nonnegative amounts.
6. Confirms the source did not change during validation.
7. Saves metadata about the preview, **not a repaired dataset**.

Limits in the current planner are **2,000,000 input bytes** and **10,000 records**. These limits and mappings are demonstration constraints, not an extensible repair engine.

## 6. Local persistence

| Data | Location | Purpose |
|---|---|---|
| Synthetic source files | data/raw/ | Local demonstration inputs |
| Monitor runs | logs/pipeline_runs.jsonl | Append-only per-run records |
| Incidents | logs/incidents/INC-*.json | Evidence and suspected cause |
| Incident register | data/tracepilot.db | SQLite statuses and review events |
| Repair previews | logs/repair_previews/PLAN-*.json | Dry-run plan/validation results |
| Orchestration | logs/orchestration_runs/FLOW-*.json | Per-workflow stage results |
| Operational events | logs/orchestration_runs/workflow_events.jsonl | Sanitized final status and error code |
| AI reviews | logs/agent_reviews/REVIEW-*.json | Agent decision and structured AI output |
| AI integrations | logs/langgraph_integrations/AI-*.json | Bridge status, source-integrity result |
| Recovery guidance | Runtime output | Classification of most recent AI integration |

Files can be inspected and modified by a local user with sufficient filesystem privileges. JSONL records are **not cryptographically append-only**, and SQLite events are **not a production-grade audit trail**.

## 7. Dashboard

The six Streamlit views are **Overview**, **Incidents**, **AI Investigations**, **Review Queue**, **Repair Previews**, and **Orchestration Runs**.

The Review Queue changes demonstration status from **OPEN** to **IN_REVIEW**, then **DEMO_APPROVED** or **DEMO_REJECTED**, with a note and self-reported actor label. These changes affect SQLite records only. They cannot authorize a production repair.

## 8. Failure handling and operations

- File reports are written using a temporary file followed by replacement in parts of the workflow; JSONL uses file locking for operational events.
- The orchestrator and bridge each use a local advisory file lock to avoid overlapping calls through those entry points.
- The Ollama call has a bounded local HTTP timeout, and the bridge subprocess has a separate timeout.
- The recovery checker translates saved integration errors into **manual recommendations**; it never automatically reruns workflows.
- Locking, checksums, schema validation, and tests reduce risks but **do not constitute a security sandbox**.

See [Operations](OPERATIONS.md) and [Security](SECURITY.md) for limitations and recovery guidance.
