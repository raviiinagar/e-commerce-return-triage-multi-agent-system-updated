"""LangGraph wiring for the Phase 1b stubbed adjudication pipeline."""

from collections.abc import Callable
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agents.data_agent import run_data_agent
from agents.image_check import run_image_check
from agents.policy_rag_agent import run_policy_rag_agent
from agents.risk_agent import run_risk_agent
from agents.text_agent import run_text_agent
from common.schemas import AdjudicationOutput, ReturnRequest, SharedState
from orchestrator.deterministic import run_deterministic_precheck
from orchestrator.fusion import fuse, to_adjudication_output


class GraphState(TypedDict, total=False):
    """LangGraph's channel schema for the fields in ``SharedState``."""

    request: Any
    precheck_passed: bool | None
    precheck_reason: str | None
    features: dict[str, Any]
    risk_score: float | None
    text_analysis: dict[str, Any]
    policy_citation: Any
    policy_assessment: dict[str, Any]
    image_check: dict[str, Any]
    fused_fraud_confidence: float | None
    verdict: Any
    justification_trail: list[str]
    escalation_dossier: str | None
    latency_ms: int | None
    run_log: list[str]
    progress_callback: Callable[[str], None] | None


def _state(values: GraphState) -> SharedState:
    return SharedState.model_validate(values)


def _notify(values: GraphState, step: str, status: str) -> None:
    """Emit a best-effort lifecycle event for interactive callers."""
    callback = values.get("progress_callback")
    if callback is not None:
        callback(f"{step}:{status}")


def _deterministic(values: GraphState) -> GraphState:
    _notify(values, "deterministic", "running")
    state = run_deterministic_precheck(_state(values))
    _notify(values, "deterministic", "complete")
    return {
        "precheck_passed": state.precheck_passed,
        "precheck_reason": state.precheck_reason,
        "policy_citation": state.policy_citation,
    }


def _data(values: GraphState) -> GraphState:
    _notify(values, "data", "running")
    state = run_data_agent(_state(values))
    _notify(values, "data", "complete")
    return {"features": state.features}


def _risk(values: GraphState) -> GraphState:
    _notify(values, "risk", "running")
    state = run_risk_agent(_state(values))
    _notify(values, "risk", "complete")
    return {"risk_score": state.risk_score}


def _text(values: GraphState) -> GraphState:
    _notify(values, "text", "running")
    state = run_text_agent(_state(values))
    _notify(values, "text", "complete")
    return {"text_analysis": state.text_analysis}


def _policy(values: GraphState) -> GraphState:
    _notify(values, "policy", "running")
    state = run_policy_rag_agent(_state(values))
    _notify(values, "policy", "complete")
    return {"policy_citation": state.policy_citation, "policy_assessment": state.policy_assessment}


def _image(values: GraphState) -> GraphState:
    _notify(values, "image", "running")
    state = run_image_check(_state(values))
    _notify(values, "image", "complete")
    return {"image_check": state.image_check}


def _fusion(values: GraphState) -> GraphState:
    _notify(values, "fusion", "running")
    state = fuse(_state(values))
    _notify(values, "fusion", "complete")
    return {
        "fused_fraud_confidence": state.fused_fraud_confidence,
        "verdict": state.verdict,
        "justification_trail": state.justification_trail,
        "escalation_dossier": state.escalation_dossier,
        "latency_ms": state.latency_ms,
    }


def build_graph():
    """Build deterministic → fan-out agents → fusion as specified in DESIGN §5."""
    graph = StateGraph(GraphState)
    graph.add_node("deterministic", _deterministic)
    graph.add_node("data", _data)
    graph.add_node("risk", _risk)
    graph.add_node("text", _text)
    graph.add_node("policy", _policy)
    graph.add_node("image", _image)
    graph.add_node("fusion", _fusion)
    graph.add_edge(START, "deterministic")
    graph.add_conditional_edges(
        "deterministic",
        lambda values: ["fusion"] if values.get("precheck_passed") is False else [
            "data", "risk", "text", "policy", "image"
        ],
        {name: name for name in ("fusion", "data", "risk", "text", "policy", "image")},
    )
    for agent in ("data", "risk", "text", "policy", "image"):
        graph.add_edge(agent, "fusion")
    graph.add_edge("fusion", END)
    return graph.compile()


_PIPELINE = build_graph()


def adjudicate(
    request: ReturnRequest, *, progress_callback: Callable[[str], None] | None = None
) -> AdjudicationOutput:
    """Run one request through the DAG and return a validated decision. latency_ms
    reflects the FULL end-to-end pipeline (agents + fusion), not just fusion."""
    from time import perf_counter
    started = perf_counter()
    initial_state = SharedState(request=request)
    graph_input = initial_state.model_dump(mode="python")
    if progress_callback is not None:
        graph_input["progress_callback"] = progress_callback
    result = _PIPELINE.invoke(graph_input)
    output = to_adjudication_output(SharedState.model_validate(result))
    output.latency_ms = max(1, round((perf_counter() - started) * 1000))
    return output
