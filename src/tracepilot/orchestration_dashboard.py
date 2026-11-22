import streamlit as st

from .orchestration_data import (
    read_orchestration_runs,
    summarize_runs,
    stage_rows,
    workflow_duration_seconds
)


def render_orchestration_runs():
    st.title("Orchestration Runs")

    st.caption(
        "End-to-end pipeline execution history "
        "and stage-level outcomes"
    )

    st.info(
        "READ-ONLY VIEW. This dashboard displays "
        "recorded workflow activity but cannot "
        "execute repairs or approve production changes."
    )

    reports, warnings = read_orchestration_runs()

    for warning in warnings:
        st.warning(warning)

    if not reports:
        st.warning(
            "No orchestration reports found. "
            "Run the local orchestrator from Terminal."
        )

        st.code(
            "python -m src.tracepilot.orchestrator "
            "--source orders_broken.csv",
            language="bash"
        )
        return

    stats = summarize_runs(reports)

    a, b, c, d = st.columns(4)

    a.metric("Total runs", stats["total"])
    b.metric("Healthy", stats["healthy"])
    c.metric(
        "Incidents validated",
        stats["incident_validated"]
    )
    d.metric("Errors", stats["errors"])

    st.divider()

    st.subheader("Workflow History")

    history = []

    for report in reports:
        history.append({
            "Workflow ID": report["orchestration_id"],
            "Started (UTC)": report["started_at_utc"],
            "Source": report.get("source_file", ""),
            "Status": report["status"],
            "Stages": len(report["stages"])
        })

    st.dataframe(
        history,
        hide_index=True,
        width="stretch"
    )

    selected = st.selectbox(
        "Select a workflow",
        options=range(len(reports)),
        format_func=lambda i: (
            reports[i]["orchestration_id"]
            + " | "
            + reports[i]["status"]
        )
    )

    report = reports[selected]

    st.divider()

    st.subheader("Workflow Details")

    left, right = st.columns(2)

    left.write(
        "**Workflow ID:**",
        report["orchestration_id"]
    )

    left.write(
        "**Pipeline run:**",
        report.get("pipeline_run_id") or "Not recorded"
    )

    left.write(
        "**Incident:**",
        report.get("incident_id") or "None"
    )

    right.write(
        "**Repair plan:**",
        report.get("repair_plan_id") or "None"
    )

    right.write(
        "**Overall status:**",
        report["status"]
    )

    duration = workflow_duration_seconds(report)

    right.write(
        "**Total duration:**",
        (
            f"{duration:.3f} seconds"
            if duration is not None
            else "Unavailable"
        )
    )

    if report["status"] == "ERROR":
        st.error(
            "This workflow ended with an error: "
            + str(report.get("error", "Unknown error"))
        )

    elif report["status"] == "HEALTHY":
        st.success(
            "The monitored source passed validation. "
            "No incident was required."
        )

    elif report["status"] == "INCIDENT_VALIDATED":
        st.success(
            "The failed source was investigated and "
            "a safe repair simulation was validated. "
            "The source remains unrepaired."
        )

    st.subheader("Stage-Level Results")

    rows = stage_rows(report)

    if rows:
        st.dataframe(
            rows,
            hide_index=True,
            width="stretch"
        )
    else:
        st.info("No stage records were captured.")

    st.subheader("Safety Status")

    if report["production_execution_allowed"] is False:
        st.info(
            "Production repair execution: DISABLED"
        )
    else:
        st.error(
            "SAFETY ALERT: The recorded workflow "
            "claims production execution was allowed. "
            "Investigate this report."
        )

    with st.expander("View complete orchestration JSON"):
        st.json(report)

    st.caption(
        "Historical local reports are not "
        "tamper-resistant audit records."
    )
