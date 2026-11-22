import json
import uuid
import sys

from typing import Any, TypedDict
from langgraph.graph import StateGraph, START, END

from .investigator import investigate, ROOT


class AgentState(TypedDict, total=False):
    incident: dict[str, Any]
    use_ai: bool
    ai_review: dict[str, Any]
    evidence: dict[str, Any]
    diagnosis: str
    recommendation: str
    decision: str
    approved: bool
    repaired: bool


def load_incident(state):
    incident = state.get("incident")

    if incident is None:
        incident = investigate()

    if incident is None:
        raise ValueError("No failed incident available.")

    return {"incident": incident}


def collect_evidence(state):
    evidence = state["incident"].get("evidence", {})

    return {
        "evidence": {
            "missing_columns": evidence.get(
                "missing_columns", []
            ),
            "unexpected_columns": evidence.get(
                "unexpected_columns", []
            ),
            "monitor_errors": evidence.get(
                "monitor_errors", []
            ),
            "read_error": evidence.get("read_error")
        }
    }


def choose_next_step(state):
    evidence = state["evidence"]

    has_evidence = any([
        evidence["missing_columns"],
        evidence["unexpected_columns"],
        evidence["monitor_errors"],
        evidence["read_error"]
    ])

    return "analyze" if has_evidence else "needs_evidence"


def analyze_failure(state):
    if state.get("use_ai", False):
        from .ai_investigator import review_incident
        review = review_incident(
            state["incident"], state["evidence"]
        )
        return {
            "diagnosis": review.diagnosis,
            "recommendation": review.recommended_action,
            "ai_review": review.model_dump()
        }

    evidence = state["evidence"]

    missing = evidence["missing_columns"]
    unexpected = evidence["unexpected_columns"]

    if evidence["read_error"]:
        diagnosis = "SOURCE_READ_FAILURE"
        recommendation = (
            "Check file availability and read errors."
        )

    elif (
        "customer_id" in missing
        and "customer_key" in unexpected
    ):
        diagnosis = "POSSIBLE_COLUMN_RENAME"
        recommendation = (
            "Investigate whether customer_id was "
            "renamed to customer_key. Verify the "
            "upstream schema before proposing a fix."
        )

    elif missing:
        diagnosis = "SCHEMA_MISMATCH"
        recommendation = (
            "Review the upstream schema and "
            "required data contract."
        )

    else:
        diagnosis = "OTHER_VALIDATION_FAILURE"
        recommendation = (
            "Review the recorded validation errors."
        )

    return {
        "diagnosis": diagnosis,
        "recommendation": recommendation
    }


def request_more_evidence(state):
    return {
        "diagnosis": "INSUFFICIENT_EVIDENCE",
        "recommendation": (
            "Collect additional pipeline logs "
            "before identifying a root cause."
        )
    }


def safety_gate(state):
    decision = (
        "REQUEST_MORE_EVIDENCE"
        if state["diagnosis"] == "INSUFFICIENT_EVIDENCE"
        else "HUMAN_REVIEW_REQUIRED"
    )

    return {
        "decision": decision,
        "approved": False,
        "repaired": False
    }


def build_workflow():
    graph = StateGraph(AgentState)

    graph.add_node("load_incident", load_incident)
    graph.add_node("collect_evidence", collect_evidence)
    graph.add_node("analyze", analyze_failure)
    graph.add_node(
        "needs_evidence", request_more_evidence
    )
    graph.add_node("safety_gate", safety_gate)

    graph.add_edge(START, "load_incident")
    graph.add_edge(
        "load_incident", "collect_evidence"
    )

    graph.add_conditional_edges(
        "collect_evidence",
        choose_next_step,
        {
            "analyze": "analyze",
            "needs_evidence": "needs_evidence"
        }
    )

    graph.add_edge("analyze", "safety_gate")
    graph.add_edge("needs_evidence", "safety_gate")
    graph.add_edge("safety_gate", END)

    return graph.compile()


def main():
    workflow = build_workflow()
    result = workflow.invoke({
        "use_ai": "--ai" in sys.argv[1:]
    })

    output_dir = ROOT / "logs" / "agent_reviews"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = (
        output_dir / f"REVIEW-{uuid.uuid4()}.json"
    )

    output_path.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8"
    )

    print("TracePilot Agent Workflow")
    print("Mode:", "AI" if result.get("use_ai") else "RULES")
    print("-------------------------")
    print("Diagnosis:", result["diagnosis"])
    print("Recommendation:", result["recommendation"])
    print("Decision:", result["decision"])
    print("Approved:", result["approved"])
    print("Repaired:", result["repaired"])
    print("Agent review saved.")


if __name__ == "__main__":
    main()
