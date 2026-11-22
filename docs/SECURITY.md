# Security model and limitations

## Security posture

TracePilot is a **local demonstration prototype**, not a production security boundary. It intentionally separates incident analysis from repair execution and restricts the implemented repair planner to an in-memory simulation.

**Do not connect it to production datasets or grant it write permissions to production systems.**

## Protected assets

- Source CSV integrity.
- Incident evidence and reports.
- Local SQLite review data.
- Configuration and API credentials.
- Local AI service boundary.
- Trust in human review versus AI-generated recommendations.

## Important trust boundaries

### 1. AI output is not an authorization

The LangGraph state machine produces a diagnosis, recommendation, and human-review-required decision. AI-generated content can be wrong, uncertain, or influenced by adversarial input in logs or column names. It must never be treated as permission to change production data.

### 2. Repair simulation is not execution

The planner accepts only a narrow **customer_key → customer_id** mapping for a controlled schema mismatch. It validates inputs, record constraints, and SHA-256 content hashes; it produces a preview report only. There is no production repair path to authorize.

### 3. Demo decisions are not authenticated approvals

The Streamlit Review Queue allows **DEMO_APPROVED** and **DEMO_REJECTED** status changes using a user-entered operator label. Those labels are self-reported. There is no identity provider, role-based access control, signed approval, or production authorization binding.

### 4. Local files are mutable

JSON, JSONL, and SQLite storage reside on the local filesystem and can be changed by sufficiently privileged local users. The log lock and per-file write patterns are operational protections, **not tamper-proof audit guarantees**. Hash checks can detect selected source changes but do not isolate a process from the host filesystem.

### 5. Local AI provider

The Ollama client connects specifically to **127.0.0.1:11434**, bypasses external HTTP proxy settings for that request, validates the response against a Pydantic schema, and fails if the local service is unavailable. The **bridge** explicitly selects the Ollama provider and **gemma3:4b**. The standalone agent can be configured separately: use the bridge for the documented local demonstration.

A network-bound loopback endpoint is not a process sandbox. Only send synthetic or properly approved evidence.

## Defensive measures implemented

- Restricted file selection for the repair planner.
- Allowlisted schema mapping with byte and row limits.
- In-memory dry run and source SHA-256 rechecks.
- No production repair permission in workflow and integration reports.
- Incident/run/review association checks in the LangGraph bridge.
- Local advisory locks on key workflow entry points.
- Structured error response validation for model output.
- Sanitized final operational events with classified error codes.
- Read-only recovery recommendations, with automatic retry disabled.
- Automated regression tests in GitHub Actions.
- Git exclusions for **.env**, local logs, venv files, raw sample data, and SQLite databases.

These controls reduce some failure modes. They do not eliminate all vulnerabilities or satisfy a regulatory compliance framework.

## Credential incident and repository history

An early version of **.env.example** contained an API key–formatted value. The main Git branch history was rewritten to remove that historical version; the cleaned branch was verified in GitHub CI. **The key must remain revoked.** Branch rewriting does not guarantee removal from every GitHub cache, retained reference, local backup, fork, or past clone.

Follow-up controls:

1. Confirm the affected credential is revoked at the provider.
2. Examine usage and billing for unexpected activity.
3. Keep historical Git backups private; retire obsolete copies after verification.
4. Never commit live secrets, including into a file named **.env.example**.
5. Consider additional secret scanning and GitHub Support guidance if cached exposure persists.
6. Do not make the repository public until a separate security review is complete.

Do not include example keys that resemble real secrets in documentation, issue comments, screenshots, or screenshots of environment files.

## Threats not fully addressed

| Threat | Current limitation |
|---|---|
| Malicious local operator | No authenticated roles or host isolation |
| Compromised model runtime | No inference process sandbox |
| Prompt injection in evidence | Prompt instructions and validation help but cannot guarantee protection |
| Report or DB tampering | No cryptographic signing or external append-only audit service |
| Untrusted filesystem | Partial symlink/path validation, not comprehensive filesystem hardening |
| Denial of service | Basic limits and timeouts, no rate limiting or service supervisor |
| Secret leakage | Local .env discipline; no managed secret store or complete automated scanner |
| Race conditions | Selected local locks and checks, no distributed transaction guarantees |
| Cloud deployment | No hardened infrastructure or production network policies |
| Real user data | No privacy classification, retention schedule, or access governance |

## Minimum requirements before production use

Implement and independently verify:

- Authentication, RBAC, separation of duties, and signed operator approvals.
- Sandboxed agent execution and least-privilege service accounts.
- Data classification, privacy controls, retention rules, and encrypted storage.
- Reliable, centralized, tamper-evident audit and incident history.
- Safe, idempotent transaction boundaries for any actual repair worker.
- Key management, rotation, secret scanning, and dependency/vulnerability monitoring.
- Secure CI/CD permissions, protected branches, code review, and release controls.
- Observability, SLOs, alerting, failure recovery, and production runbooks.
- Security, integration, load, and adversarial testing with independent review.

## Responsible project description

Use language such as **"local-first AI-assisted pipeline investigation prototype with in-memory repair previews"**. Do not call it an autonomously self-healing production system, an authenticated approval engine, or a certified secure platform.
