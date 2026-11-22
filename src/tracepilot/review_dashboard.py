import json

from contextlib import closing

import streamlit as st

from .investigator import ROOT
from .dashboard_data import read_json_reports
from .incident_store import (
    connect,
    import_incidents,
    list_incidents,
    list_review_events,
    start_review,
    record_demo_decision
)


def get_original_report(incident_id):
    """Read stored investigation evidence."""

    with closing(connect()) as conn:
        row = conn.execute(
            """
            SELECT source_json
            FROM incidents
            WHERE incident_id = ?
            """,
            (incident_id,)
        ).fetchone()

    if row is None:
        return {}

    return json.loads(row["source_json"])


def show_ai_review(incident_id):
    """Display the most recent matching AI review."""

    reviews, warnings = read_json_reports(
        ROOT / "logs" / "agent_reviews"
    )

    for warning in warnings:
        st.warning(warning)

    matches = [
        review
        for review in reviews
        if (
            isinstance(review.get("incident"), dict)
            and review["incident"].get("incident_id")
            == incident_id
        )
    ]

    st.subheader("Agent Investigation")

    if not matches:
        st.info(
            "No linked agent review was found "
            "for this incident."
        )
        return

    review = matches[0]

    mode = (
        "AI"
        if review.get("use_ai")
        else "Rule-based"
    )

    st.caption(f"Investigation mode: {mode}")

    st.write(
        "**Diagnosis:**",
        review.get("diagnosis", "Unavailable")
    )

    st.write(
        "**Recommendation:**",
        review.get("recommendation", "Unavailable")
    )

    ai = review.get("ai_review") or {}

    if ai:
        st.write(
            "**AI explanation:**",
            ai.get("explanation", "Unavailable")
        )

        st.write(
            "**Uncertainty:**",
            ai.get("uncertainty", "Unavailable")
        )


def show_review_controls(incident):
    """Record demo decisions; never execute repairs."""

    incident_id = incident["incident_id"]
    status = incident["status"]

    st.subheader("Human Review Controls")

    st.warning(
        "LOCAL DEMO ONLY. Operator labels are "
        "not authenticated. Demo acceptance "
        "does not authorize repair execution."
    )

    if status == "OPEN":

        with st.form("start_review_form"):
            operator = st.text_input(
                "Operator label",
                placeholder="Enter reviewer label"
            )

            submitted = st.form_submit_button(
                "Begin demo review",
                type="primary"
            )

            if submitted:
                try:
                    start_review(
                        incident_id,
                        operator
                    )

                    st.rerun()

                except ValueError as exc:
                    st.error(str(exc))

    elif status == "IN_REVIEW":

        with st.form("decision_form"):

            operator = st.text_input(
                "Operator label"
            )

            reason = st.text_area(
                "Reason for your decision",
                placeholder=(
                    "Explain the evidence "
                    "behind your decision."
                )
            )

            confirmed = st.checkbox(
                "I understand that this decision "
                "is for demonstration only and "
                "will not execute any repair."
            )

            left, right = st.columns(2)

            with left:
                accepted = st.form_submit_button(
                    "Accept (demo only)"
                )

            with right:
                rejected = st.form_submit_button(
                    "Reject (demo only)"
                )

            if accepted or rejected:

                if not confirmed:
                    st.error(
                        "Confirm the demo-only "
                        "restriction first."
                    )

                else:
                    decision = (
                        "DEMO_APPROVED"
                        if accepted
                        else "DEMO_REJECTED"
                    )

                    try:
                        record_demo_decision(
                            incident_id,
                            operator,
                            decision,
                            reason
                        )

                        st.rerun()

                    except ValueError as exc:
                        st.error(str(exc))

    else:
        st.info(
            "This incident already has a "
            "recorded demo decision. "
            "No further transition is available."
        )


def render_review_queue():
    st.caption(
        "Persistent incident reviews and "
        "audit history"
    )

    if st.button("Import new incident reports"):
        result = import_incidents()

        st.success(
            f"Imported {result['imported']} "
            "new incidents."
        )

        for error in result["errors"]:
            st.error(error)

    incidents = list_incidents()

    if not incidents:
        st.warning(
            "No incidents in the database. "
            "Import incident reports first."
        )
        return

    st.subheader("Incident Queue")

    rows = []

    for incident in incidents:
        rows.append({
            "Incident ID": incident["incident_id"],
            "Status": incident["status"],
            "Severity": incident["severity"],
            "Issue Type": incident["issue_type"]
        })

    st.dataframe(
        rows,
        hide_index=True,
        width="stretch"
    )

    index = st.selectbox(
        "Select an incident to review",
        options=range(len(incidents)),
        format_func=lambda i: (
            incidents[i]["incident_id"]
            + " | "
            + incidents[i]["status"]
        )
    )

    current = incidents[index]
    incident_id = current["incident_id"]

    st.divider()

    a, b, c = st.columns(3)

    a.metric("Status", current["status"])
    b.metric("Severity", current["severity"])
    c.metric("Issue Type", current["issue_type"])

    original = get_original_report(incident_id)

    st.subheader("Incident Evidence")

    st.write(
        "**Suspected cause:**",
        (original.get("analysis") or {}).get(
            "hypothesis",
            "No hypothesis recorded."
        )
    )

    st.json(
        original.get("evidence") or {}
    )

    show_ai_review(incident_id)

    st.divider()

    show_review_controls(current)

    st.divider()
    st.subheader("Review Audit History")

    events = list_review_events(incident_id)

    if events:
        event_rows = []

        for event in events:
            event_rows.append({
                "Time (UTC)": event["created_at_utc"],
                "Action": event["action"],
                "Operator Label": event["actor_label"],
                "Reason": event["note"]
            })

        st.dataframe(
            event_rows,
            hide_index=True,
            width="stretch"
        )

    else:
        st.info("No review events recorded.")

    st.caption(
        "Operator labels are self-reported. "
        "This local audit log is not yet "
        "tamper-resistant or identity-verified."
    )
