from pathlib import Path

import streamlit as st

from .repair_preview_data import (
    read_previews,
    schema_comparison,
    revalidate_preview,
)


def render_repair_previews():
    st.title("Repair Previews")

    st.caption(
        "Inspect saved repair simulations and "
        "revalidate original source files."
    )

    st.warning(
        "READ-ONLY PROTOTYPE. No repair execution "
        "is available. Historical validation is "
        "not production authorization."
    )

    reports, warnings = read_previews()

    for warning in warnings:
        st.warning(warning)

    if not reports:
        st.info(
            "No repair previews found. Run the "
            "repair planner to create a report."
        )
        st.code(
            "python -m src.tracepilot.repair_planner",
            language="bash",
        )
        return

    st.subheader("Saved Repair Plans")

    choice = st.selectbox(
        "Select a repair preview",
        options=range(len(reports)),
        format_func=lambda i: (
            reports[i]["plan"]["plan_id"]
            + " | "
            + reports[i]["validation"]["status"]
        ),
    )

    report = reports[choice]
    plan = report["plan"]
    validation = report["validation"]

    st.divider()

    a, b, c = st.columns(3)

    a.metric(
        "Recorded validation",
        validation["status"],
    )
    b.metric(
        "Records checked",
        validation.get("records_checked", "N/A"),
    )
    c.metric("Production execution", "DISABLED")

    st.caption(
        "These values come from a historical report."
    )

    st.subheader("Repair Proposal")

    st.write("**Incident:**", plan["incident_id"])
    st.write(
        "**Action:**",
        plan.get("action", "Unknown"),
    )
    st.write(
        "**Source file:**",
        Path(plan["source_file"]).name,
    )
    st.write(
        "**Execution mode:**",
        plan.get("execution_mode", "Unknown"),
    )

    st.subheader("Schema Comparison")

    rows = schema_comparison(report)

    if rows:
        st.dataframe(
            rows,
            hide_index=True,
            width="stretch",
        )
    else:
        st.error("Invalid schema comparison.")

    st.subheader("Recorded Validation Result")
    st.json(validation)

    st.divider()
    st.subheader("Revalidate Original Source")

    st.write(
        "Run fresh safety checks in memory. "
        "The original CSV will not be repaired."
    )

    if st.button(
        "Revalidate source (memory only)",
        type="primary",
    ):
        passed, result = revalidate_preview(report)

        if passed:
            st.success(
                "Fresh validation passed. "
                "No repair was executed."
            )
            st.json(result)
        else:
            st.error(
                "Fresh validation rejected the plan."
            )
            st.code(str(result))

    st.divider()

    st.info(
        "A successful simulation does not authorize "
        "a production repair. Demo review decisions "
        "also cannot authorize execution."
    )
