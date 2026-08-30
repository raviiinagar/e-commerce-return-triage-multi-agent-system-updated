"""Frozen Pydantic contracts shared by the orchestration pipeline."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Verdict(str, Enum):
    AUTO_APPROVE = "Auto-Approve"
    AUTO_REJECT = "Auto-Reject"
    ESCALATE = "Escalate"


class OrderInput(BaseModel):
    order_id: str
    sku: str
    category: str
    order_value: float = Field(ge=0)
    order_date: date
    delivery_scan_confirmed: bool
    event_adjacent: bool
    days_since_delivery: int = Field(ge=0)
    expected_item_description: str | None = None
    occasion_type: Literal[
        "none",
        "wedding",
        "festival_diwali",
        "christmas",
        "independence_day_sale",
        "general_sale",
    ] = "none"

    @model_validator(mode="after")
    def derive_event_adjacent(self) -> "OrderInput":
        """Preserve explicit event data while making occasions event-adjacent by definition."""
        self.event_adjacent = self.event_adjacent or self.occasion_type != "none"
        return self


class AccountInput(BaseModel):
    account_id: str
    account_age_days: int = Field(ge=0)
    total_orders: int = Field(ge=0)
    total_returns: int = Field(ge=0)
    return_to_order_ratio: float = Field(ge=0)
    prior_fraud_flags: int = Field(ge=0)
    trust_tier: str | None = None


class ReturnRequest(BaseModel):
    """The API input package specified in DESIGN §16.1."""

    model_config = ConfigDict(extra="forbid")

    return_id: str
    order: OrderInput
    account: AccountInput
    reason_text: str = Field(min_length=1)
    image_ref: str | None = None
    image_path: str | None = None
    image_url: str | None = None


class PolicyCitation(BaseModel):
    clause_id: str
    text: str


class AdjudicationOutput(BaseModel):
    """Structured decision returned by the orchestrator (DESIGN §5.2)."""

    model_config = ConfigDict(extra="forbid")

    return_id: str
    verdict: Verdict
    risk_score: float = Field(ge=0, le=1)
    fused_fraud_confidence: float = Field(ge=0, le=1)
    policy_citation: PolicyCitation
    policy_assessment: dict[str, Any] | None = None  # RAG generation: LLM compliance judgment over the retrieved clause
    justification_trail: list[str]
    escalation_dossier: str | None = None
    latency_ms: int = Field(ge=0)


class SharedState(BaseModel):
    """Orchestrator-owned state. Agents only read/write their named outputs."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    request: ReturnRequest
    precheck_passed: bool | None = None
    precheck_reason: str | None = None
    features: dict[str, Any] = Field(default_factory=dict)
    risk_score: float | None = Field(default=None, ge=0, le=1)
    text_analysis: dict[str, Any] = Field(default_factory=dict)
    policy_citation: PolicyCitation | None = None
    policy_assessment: dict[str, Any] = Field(default_factory=dict)
    image_check: dict[str, Any] = Field(default_factory=dict)
    fused_fraud_confidence: float | None = Field(default=None, ge=0, le=1)
    verdict: Verdict | None = None
    justification_trail: list[str] = Field(default_factory=list)
    escalation_dossier: str | None = None
    latency_ms: int | None = Field(default=None, ge=0)
    run_log: list[str] = Field(default_factory=list)
