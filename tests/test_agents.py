from datetime import date

from agents.image_agent import run_image_agent
from common.schemas import AccountInput, OrderInput, ReturnRequest, SharedState


def test_agent_stubs_importable() -> None:
    import agents.data_agent  # noqa: F401


def test_image_agent_is_a_strict_noop_without_an_image() -> None:
    state = SharedState(
        request=ReturnRequest(
            return_id="R-IMAGE-NONE",
            reason_text="Size did not fit.",
            order=OrderInput(order_id="O-1", sku="APP-1", category="apparel", order_value=1000, order_date=date(2026, 1, 1), delivery_scan_confirmed=True, event_adjacent=False, days_since_delivery=2),
            account=AccountInput(account_id="A-1", account_age_days=100, total_orders=5, total_returns=0, return_to_order_ratio=0, prior_fraud_flags=0),
        )
    )

    result = run_image_agent(state)

    assert result.image_check == {"mismatch": "none", "confidence": 0.0, "note": "No image supplied; image check skipped."}
    assert "skipped Gemini vision" in result.run_log[-1]
