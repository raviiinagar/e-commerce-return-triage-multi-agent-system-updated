"""SQLite-backed behavioural feature retrieval for return requests."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from common.schemas import SharedState


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "mock_orders.db"

FEATURE_QUERY = """
    SELECT
        a.account_age_days,
        a.total_orders,
        a.total_returns,
        a.return_to_order_ratio,
        a.prior_fraud_flags,
        o.order_value,
        rr.days_since_delivery,
        o.delivery_scan_confirmed,
        o.event_adjacent,
        o.category
    FROM orders AS o
    JOIN accounts AS a ON a.account_id = o.account_id
    JOIN return_requests AS rr ON rr.order_id = o.order_id
    WHERE a.account_id = ? AND o.order_id = ?
    LIMIT 1
"""

FEATURE_NAMES = (
    "account_age_days",
    "total_orders",
    "total_returns",
    "return_to_order_ratio",
    "prior_fraud_flags",
    "order_value",
    "days_since_delivery",
    "delivery_scan_confirmed",
    "event_adjacent",
    "category",
)

# Return-window length per category (mirrors data/policies/clause_index.json and
# the risk model's feature set). Added to the behavioural vector so the model can
# read days_since_delivery relative to the window (late-return signal).
_CATEGORY_WINDOW_DAYS = {"electronics": 7, "apparel": 10, "footwear": 10, "beauty": 7, "innerwear": 0, "grocery": 0}


def _window_for(category: object) -> int:
    return _CATEGORY_WINDOW_DAYS.get(str(category).strip().lower(), 7)


def run_data_agent(state: SharedState) -> SharedState:
    """Populate exactly the behavioural vector for the request account and order."""
    request = state.request
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        row = connection.execute(
            FEATURE_QUERY, (request.account.account_id, request.order.order_id)
        ).fetchone()

    if row is None:
        # No mock-DB record (e.g., a custom/pasted request or a live production call) —
        # use the behavioural facts carried in the request itself.
        order, account = request.order, request.account
        state.features = {
            "account_age_days": account.account_age_days,
            "total_orders": account.total_orders,
            "total_returns": account.total_returns,
            "return_to_order_ratio": account.return_to_order_ratio,
            "prior_fraud_flags": account.prior_fraud_flags,
            "order_value": order.order_value,
            "days_since_delivery": order.days_since_delivery,
            "return_window_days": _window_for(order.category),
            "delivery_scan_confirmed": bool(order.delivery_scan_confirmed),
            "event_adjacent": bool(order.event_adjacent),
            "category": order.category,
        }
        state.run_log.append("data_agent: used request-provided features (no mock-DB record)")
        return state

    features = dict(zip(FEATURE_NAMES, row, strict=True))
    features["delivery_scan_confirmed"] = bool(features["delivery_scan_confirmed"])
    features["event_adjacent"] = bool(features["event_adjacent"])
    features["return_window_days"] = _window_for(features["category"])
    state.features = features
    state.run_log.append("data_agent: retrieved behavioural features from SQLite")
    return state


run = run_data_agent
