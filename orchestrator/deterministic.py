"""Deterministic return-policy gates applied before the agent fan-out."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from common.schemas import PolicyCitation, SharedState

PROJECT_ROOT = Path(__file__).resolve().parents[1]
POLICY_DIR = PROJECT_ROOT / "data" / "policies"
CLAUSE_INDEX_PATH = POLICY_DIR / "clause_index.json"
CATEGORY_ALIASES = {"apparel": "apparel_footwear", "footwear": "apparel_footwear"}


@lru_cache(maxsize=1)
def _clauses_by_category() -> dict[str, dict[str, Any]]:
    clauses = json.loads(CLAUSE_INDEX_PATH.read_text(encoding="utf-8"))["clauses"]
    return {str(clause["category"]): clause for clause in clauses}


def _policy_category(category: str) -> str:
    return CATEGORY_ALIASES.get(category.strip().lower(), category.strip().lower())


def citation_for_clause(clause: dict[str, Any]) -> PolicyCitation:
    """Return authoritative clause text for short-circuit output citations."""
    document = (POLICY_DIR / str(clause["doc"])).read_text(encoding="utf-8")
    match = re.search(
        rf"^## \[{re.escape(str(clause['clause_id']))}\].*?(?=^## |\Z)",
        document,
        flags=re.MULTILINE | re.DOTALL,
    )
    return PolicyCitation(
        clause_id=str(clause["clause_id"]),
        text=match.group(0).strip() if match else str(clause["title"]),
    )


def run_deterministic_precheck(state: SharedState) -> SharedState:
    """Reject non-returnables and windows more than one day late.

    A request exactly one day outside its window intentionally proceeds to
    fusion, where it becomes a human-review policy edge.
    """
    order = state.request.order
    clause = _clauses_by_category().get(_policy_category(order.category))
    if clause is None:
        state.precheck_passed = True
        state.precheck_reason = f"No indexed category policy for {order.category!r}; defer to policy retrieval."
        state.run_log.append("deterministic: passed (no indexed policy)")
        return state

    citation = citation_for_clause(clause)
    if not bool(clause["returnable"]):
        state.precheck_passed = False
        state.precheck_reason = f"{citation.clause_id}: {clause['title']} — {order.category} is non-returnable."
        state.policy_citation = citation
        state.run_log.append(f"deterministic: hard reject via {citation.clause_id}")
        return state

    window_days = int(clause["window_days"])
    if order.days_since_delivery > window_days + 1:
        state.precheck_passed = False
        state.precheck_reason = (
            f"{citation.clause_id}: {order.days_since_delivery} days since delivery exceeds "
            f"the {window_days}-day return window by more than one day."
        )
        state.policy_citation = citation
        state.run_log.append(f"deterministic: hard reject via {citation.clause_id}")
        return state

    state.precheck_passed = True
    state.precheck_reason = (
        f"{citation.clause_id}: initial policy check passed; "
        f"{order.days_since_delivery}/{window_days} days is not a hard-fail window breach."
    )
    state.run_log.append("deterministic: passed")
    return state


run = run_deterministic_precheck
