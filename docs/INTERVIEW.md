# Explaining TracePilot in an interview

This page is designed to be accurate, easy to speak aloud, and specific enough for a data-engineering interview.

## One-sentence description

"TracePilot is a local data-pipeline reliability prototype that detects failures, links evidence to an incident, uses a constrained AI workflow for investigation, and validates a possible repair **without executing it**."

## 30-second explanation

"A data pipeline can fail even when the source file is present. In my example, an upstream CSV uses customer_key, but the downstream data contract expects customer_id. TracePilot detects that mismatch, creates an incident, records the evidence, and generates a controlled in-memory preview of the column rename. A LangGraph agent can ask a local Ollama model for a structured explanation, but the AI cannot approve or execute changes. A Streamlit dashboard shows the incident, review history, repair preview, and workflow status."

## Two-minute technical walkthrough

1. **Monitoring:** Python's CSV reader checks the expected schema and basic record completeness, then writes a new monitor record.
2. **Incident creation:** The investigator links the failed run to an incident, records actual versus expected columns, and labels the rename a hypothesis rather than proven root cause.
3. **Orchestration:** A Python orchestrator runs monitoring, investigation, SQLite persistence, and repair preview in sequence, saving stage outcomes.
4. **Repair simulation:** The planner allows only the specified mapping, checks the source path and hash, validates records in memory, and writes a preview report rather than a transformed file.
5. **AI investigation:** A LangGraph state machine collects evidence, calls local Ollama through a structured JSON contract, and returns **HUMAN_REVIEW_REQUIRED**. The bridge links that review to the right incident and verifies source integrity.
6. **Review and observability:** Streamlit shows six views. SQLite records demo review actions; JSONL operational events classify workflow outcomes. Recovery guidance is read-only.
7. **Quality:** GitHub Actions runs the automated Python test suite; at the documented checkpoint, **66 tests passed**.

## Questions recruiters may ask

### Why use LangGraph?

"The graph makes the investigation steps explicit: load incident, collect evidence, decide whether evidence is sufficient, analyze, and apply a safety gate. It keeps the decision state visible and prevents the AI result from directly becoming a repair command."

### Why Ollama rather than a cloud model?

"Local inference is useful for demonstrating the architecture without requiring a paid API key. The bridge explicitly routes requests to localhost. It does not mean that a local model is automatically accurate or fully secure."

### What exactly does the AI do?

"It produces a structured diagnosis, supporting evidence, explanation, uncertainty, and recommended human verification. It does not prove the cause or perform a repair."

### What does DRY_RUN_PASSED mean?

"The specific allowlisted transformation was validated in memory against the supplied file. It is not approval to change the source, and it does not guarantee a production repair would be safe."

### How do you prevent AI from modifying data?

"The model is used through an investigation interface, not a data-write interface. The planner performs only in-memory transformation. The bridge checks the source SHA-256 hash before and after AI execution. These are prototype safety measures, not a complete process sandbox."

### Why SQLite?

"It gives the demonstration persistent incident status and review-event records without a managed database service. I would revisit storage, authorization, and audit durability for a production deployment."

### What happens if the model fails?

"The bridge returns an ERROR report rather than reporting success. A separate read-only recovery checker classifies issues such as an unavailable local AI service, a timeout, stale workflow linkage, or changed source. Retrying is a manual operator decision."

### What is verified by CI?

"The automated suite covers expected business logic, source integrity, invalid data, unsafe flags, and provider routing. GitHub CI confirms those tests pass on a clean Linux runner. It does not prove real Ollama inference or production deployment."

### What would you improve next?

"First, I would add authenticated operator roles, centrally retained audit events, stronger sandboxing and secrets handling, integration with a real orchestration platform, idempotent workflows, alerting, and independent security testing. Actual production repair would remain a separate, tightly controlled service."

## Suggested portfolio wording

**TracePilot — AI-Assisted Pipeline Incident Intelligence**

"Designed and built a local-first pipeline reliability prototype using Python, LangGraph, Ollama, Streamlit, and SQLite. Implemented schema-failure detection, linked incident evidence, structured AI review, an allowlisted SHA-256-validated repair simulation, operational logging, and automated GitHub Actions tests. Production repair execution remains intentionally disabled."

## A claim to avoid

Do **not** say "I built an enterprise AI system that automatically fixes broken production data pipelines." TracePilot does not do that. A precise explanation of the implemented boundaries is stronger technical evidence than overstating its maturity.

For a step-by-step demonstration, see [Demo](DEMO.md). For limitations, see [Security](SECURITY.md).
