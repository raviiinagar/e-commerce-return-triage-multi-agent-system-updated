"""Gemini-backed, schema-constrained analysis of a return reason."""

from __future__ import annotations

from pydantic import BaseModel, Field

from common.llm_client import LLMClient
from common.schemas import SharedState


class TextAnalysis(BaseModel):
    """The narrow intent signal contract consumed by the orchestrator."""

    implausible: bool
    contradictory: bool
    sarcastic: bool
    rationale: str = Field(min_length=1, max_length=600)


def _prompt(state: SharedState) -> str:
    order = state.request.order
    return f"""You are a cautious e-commerce return reviewer. Analyze only the customer's
return reason against the provided order facts. Do not infer facts not supplied.

Return reason: {state.request.reason_text!r}
Order category: {order.category}
Order value: {order.order_value}
Days since delivery: {order.days_since_delivery}
Delivery scan confirmed: {order.delivery_scan_confirmed}
Event-adjacent purchase: {order.event_adjacent}

Set implausible only when the stated claim is materially unlikely or unsupported by these
facts. Set contradictory only when it conflicts with an explicit supplied fact. Set sarcastic
only when the text itself is clearly sarcastic or evasive. Give a short, factual rationale.
"""


def run_text_agent(state: SharedState) -> SharedState:
    """Write intent flags, degrading safely if Gemini is unavailable or malformed."""
    try:
        analysis = LLMClient().structured_json(_prompt(state), TextAnalysis)
        state.text_analysis = analysis.model_dump()
        state.run_log.append("text_agent: Gemini structured analysis completed")
    except Exception as error:  # Runtime LLM failures must never stop adjudication.
        state.text_analysis = {
            "implausible": False,
            "contradictory": False,
            "sarcastic": False,
            "rationale": f"Text analysis unavailable; defaulted to neutral flags ({type(error).__name__}).",
        }
        state.run_log.append("text_agent: Gemini unavailable; neutral fallback applied")
    return state


run = run_text_agent
