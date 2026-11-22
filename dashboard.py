import streamlit as st

from src.tracepilot.investigator import ROOT
from src.tracepilot.dashboard_data import (
    read_pipeline_runs,
    read_json_reports
)


st.set_page_config(
    page_title="TracePilot | Incident Intelligence",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)


def load_data():
    runs, run_warnings = read_pipeline_runs(
        ROOT / "logs" / "pipeline_runs.jsonl"
    )

    incidents, incident_warnings = read_json_reports(
        ROOT / "logs" / "incidents"
    )

    reviews, review_warnings = read_json_reports(
        ROOT / "logs" / "agent_reviews"
    )

    warnings = (
        run_warnings
        + incident_warnings
        + review_warnings
    )

    return runs, incidents, reviews, warnings


runs, incidents, reviews, warnings = load_data()

with st.sidebar:
    st.title("TracePilot")
    st.caption("PIPELINE INTELLIGENCE")

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Incidents",
            "AI Investigations",
            "Review Queue",
            "Repair Previews",
            "Orchestration Runs"
        ]
    )

    st.divider()

    st.caption("Environment: Local development")
    st.caption("Execution mode: Read-only")

    if st.button("Refresh dashboard"):
        st.rerun()


st.title(page)
st.caption(
    "AI-assisted data pipeline reliability "
    "and incident investigation"
)

st.info(
    "Read-only dashboard. Human approvals and "
    "repair execution are not available yet."
)

for warning in warnings:
    st.warning(warning)


if page == "Overview":

    failed = sum(
        run.get("status") == "FAILED"
        for run in runs
    )

    passed = sum(
        run.get("status") == "PASSED"
        for run in runs
    )

    open_incidents = sum(
        item.get("status") == "OPEN"
        for item in incidents
    )

    ai_reviews = sum(
        review.get("use_ai") is True
        for review in reviews
    )

    columns = st.columns(4)

    values = [
        ("Pipeline Runs", len(runs)),
        ("Failed Runs", failed),
        ("Open Incidents", open_incidents),
        ("AI Reviews", ai_reviews)
    ]

    for column, (label, value) in zip(columns, values):
        with column:
            st.metric(
                label=label,
                value=value,
                border=True
            )

    st.subheader("Pipeline Health")

    if runs:
        latest = runs[0]

        st.write(
            "Latest recorded execution:",
            latest.get("status", "UNKNOWN")
        )

        st.caption(
            "Counts are historical recorded runs, "
            "not live pipeline availability."
        )

        st.progress(
            passed / len(runs),
            text=(
                f"{passed} passed out of "
                f"{len(runs)} recorded runs"
            )
        )

        st.subheader("Recent Executions")

        rows = []

        for run in runs[:30]:
            rows.append({
                "Time (UTC)": run.get(
                    "timestamp_utc", ""
                ),
                "Run ID": run.get("run_id", ""),
                "Status": run.get("status", ""),
                "Rows Checked": run.get(
                    "rows_checked", 0
                ),
                "Error Count": len(
                    run.get("errors") or []
                )
            })

        st.dataframe(
            rows,
            hide_index=True,
            width="stretch"
        )

    else:
        st.warning(
            "No pipeline executions found. "
            "Run the simulator and monitor first."
        )


elif page == "Incidents":

    st.subheader("Incident Register")

    if not incidents:
        st.warning("No incident reports found.")

    else:
        incident_index = st.selectbox(
            "Select an incident",
            options=range(len(incidents)),
            format_func=lambda index: (
                incidents[index].get(
                    "incident_id", "Unknown incident"
                )
            )
        )

        incident = incidents[incident_index]
        evidence = incident.get("evidence") or {}
        analysis = incident.get("analysis") or {}

        a, b, c = st.columns(3)

        a.metric(
            "Status",
            incident.get("status", "UNKNOWN")
        )

        b.metric(
            "Severity",
            incident.get("severity", "UNKNOWN")
        )

        c.metric(
            "Issue Type",
            incident.get("issue_type", "UNKNOWN")
        )

        st.subheader("Investigation Findings")

        st.write(
            "**Suspected cause:**",
            analysis.get(
                "hypothesis", "No hypothesis recorded."
            )
        )

        st.write(
            "**Recommended action:**",
            incident.get(
                "recommended_action",
                "No recommendation recorded."
            )
        )

        st.subheader("Evidence")

        st.json(evidence)

        st.subheader("Safety Controls")

        st.write(
            "Approval required:",
            incident.get("approval_required", True)
        )

        st.write(
            "Repair executed:",
            incident.get("repair_executed", False)
        )

        st.caption(
            "These values are read from historical "
            "reports, not verified against an "
            "execution or approval service."
        )


elif page == "AI Investigations":

    st.subheader("Agent Investigation History")

    if not reviews:
        st.warning("No agent reviews found.")

    else:
        review_index = st.selectbox(
            "Select an investigation",
            options=range(len(reviews)),
            format_func=lambda index: (
                reviews[index].get(
                    "_report_filename",
                    "Unknown review"
                )
            )
        )

        review = reviews[review_index]

        mode = (
            "Local or API AI"
            if review.get("use_ai")
            else "Rule-based"
        )

        st.caption(f"Investigation mode: {mode}")

        st.subheader("Diagnosis")
        st.write(
            review.get("diagnosis", "Unavailable")
        )

        st.subheader("Recommendation")
        st.write(
            review.get(
                "recommendation", "Unavailable"
            )
        )

        ai_detail = review.get("ai_review")

        if ai_detail:
            st.subheader("AI Explanation")
            st.write(
                ai_detail.get(
                    "explanation", "Unavailable"
                )
            )

            st.subheader("Supporting Evidence")
            st.write(
                ai_detail.get(
                    "supporting_evidence", []
                )
            )

            st.subheader("Uncertainty")
            st.write(
                ai_detail.get(
                    "uncertainty", "Unavailable"
                )
            )

        st.divider()

        st.write(
            "Decision:",
            review.get("decision", "UNKNOWN")
        )

        st.write(
            "Approved:",
            review.get("approved", False)
        )

        st.write(
            "Repaired:",
            review.get("repaired", False)
        )

        with st.expander("View complete investigation JSON"):
            st.json(review)


elif page == "Orchestration Runs":
    from src.tracepilot.orchestration_dashboard import render_orchestration_runs
    render_orchestration_runs()

elif page == "Repair Previews":
    from src.tracepilot.repair_dashboard import render_repair_previews
    render_repair_previews()

elif page == "Review Queue":
    from src.tracepilot.review_dashboard import (
        render_review_queue
    )

    render_review_queue()


st.divider()

st.caption(
    "TracePilot | Local development prototype | "
    "No automated repair permissions"
)
