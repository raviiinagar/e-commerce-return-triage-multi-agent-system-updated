from datetime import date

import pytest

from common.schemas import AccountInput, OrderInput, PolicyCitation, ReturnRequest, SharedState, Verdict
from orchestrator.fusion import _empty_box, fuse


def _state(*, occasion_type: str = "none", days_since_delivery: int = 2, order_value: float = 5000, event_adjacent: bool = False, risk_score: float = 0.15, return_ratio: float = 0.05, prior_flags: int = 0) -> SharedState:
    return SharedState(
        request=ReturnRequest(
            return_id="R-TEST",
            order=OrderInput(
                order_id="O-TEST",
                sku="SKU-TEST",
                category="apparel",
                order_value=order_value,
                order_date=date(2026, 1, 1),
                delivery_scan_confirmed=True,
                event_adjacent=event_adjacent,
                days_since_delivery=days_since_delivery,
                occasion_type=occasion_type,
            ),
            account=AccountInput(
                account_id="A-TEST",
                account_age_days=365,
                total_orders=20,
                total_returns=1,
                return_to_order_ratio=return_ratio,
                prior_fraud_flags=prior_flags,
            ),
            reason_text="Size did not fit.",
        ),
        risk_score=risk_score,
        text_analysis={},
        policy_citation=PolicyCitation(clause_id="RET-LIFE", text="Lifestyle apparel/footwear: returns accepted within 10 days."),
    )


def test_occasion_wardrobing_escalates_and_derives_event_adjacency() -> None:
    state = _state(occasion_type="independence_day_sale", days_since_delivery=2, order_value=28_000)

    result = fuse(state)

    assert result.request.order.event_adjacent is True
    assert result.verdict is Verdict.ESCALATE
    assert any("occasion_type = independence_day_sale" in line for line in result.justification_trail)


def test_last_day_high_value_return_escalates() -> None:
    result = fuse(_state(days_since_delivery=9, order_value=40_000))

    assert result.verdict is Verdict.ESCALATE
    assert any("days_remaining_in_window = 1" in line for line in result.justification_trail)


def test_last_day_return_escalates_even_when_reason_flagged_implausible() -> None:
    # DEMO-LATE-02 shape: near-deadline, occasion-tagged, sub-25k value, and the
    # Text agent flags the reason implausible. Timing must still force Escalate
    # (never Auto-Approve) — an implausible near-deadline return is not benign.
    state = _state(days_since_delivery=9, order_value=20_918.21, occasion_type="general_sale")
    state.text_analysis = {"implausible": True}

    result = fuse(state)

    assert result.verdict is Verdict.ESCALATE
    assert any("days_remaining_in_window = 1" in line for line in result.justification_trail)


@pytest.mark.parametrize("reason", [
    "the box was empty, nothing was inside",
    "Delivery says received, but the box was empty.",
    "Package was delivered; there was nothing in it.",
    "The scan says delivered but no item was inside.",
    "the package was empty",
    "the item was missing from the package",
    "empty box",
])
def test_empty_box_detector_matches_natural_phrasings(reason: str) -> None:
    assert _empty_box(reason) is True


@pytest.mark.parametrize("reason", [
    "The size is too small, it doesn't fit.",
    "Color looks different from the website photos.",
    "The box was slightly dented but product is okay.",
    "Changed my mind and no longer need this item.",
])
def test_empty_box_detector_ignores_legitimate_reasons(reason: str) -> None:
    assert _empty_box(reason) is False


def test_empty_box_on_confirmed_delivery_escalates_even_for_risky_account() -> None:
    # DEMO-001 shape: risky account, high value, "the box was empty" on a scanned
    # delivery. Policy forbids auto-approval; our design escalates to a human for
    # ANY account rather than auto-deciding a contested empty-box claim.
    state = _state(days_since_delivery=8, order_value=45_000, risk_score=0.99, return_ratio=0.67, prior_flags=1)
    state.request.order.category = "electronics"
    state.request.reason_text = "the box was empty, nothing was inside"

    result = fuse(state)

    assert result.verdict is Verdict.ESCALATE
    assert any("delivery_scan_confirmed = true" in line for line in result.justification_trail)


def test_new_rules_do_not_fire_for_normal_low_value_in_window_return() -> None:
    result = fuse(_state(days_since_delivery=2, order_value=5_000))

    assert result.verdict is Verdict.AUTO_APPROVE
    assert not any("wardrobing" in line for line in result.justification_trail)


def test_electronics_functional_complaint_routes_to_service_centre() -> None:
    state = _state(days_since_delivery=3, risk_score=0.15)
    state.request.order.category = "electronics"
    state.policy_citation = PolicyCitation(clause_id="RET-ELEC", text="Electronics: replacement only within 7 days.")
    state.request.reason_text = "the phone keeps hanging, apps crash"

    result = fuse(state)

    assert result.verdict is Verdict.ESCALATE
    assert any("replacement-only under RET-ELEC" in line for line in result.justification_trail)


def test_electronics_doa_remains_auto_approvable_at_day_two() -> None:
    state = _state(days_since_delivery=2, risk_score=0.15)
    state.request.order.category = "electronics"
    state.policy_citation = PolicyCitation(clause_id="RET-ELEC", text="Electronics: replacement only within 7 days.")
    state.request.reason_text = "dead on arrival, it won't power on"

    result = fuse(state)

    assert result.verdict is Verdict.AUTO_APPROVE
    assert not any("replacement-only under RET-ELEC" in line for line in result.justification_trail)


def test_service_centre_rule_is_inert_for_non_electronics_change_of_mind() -> None:
    state = _state(days_since_delivery=2, risk_score=0.15)
    state.request.reason_text = "Changed my mind and no longer need this item."

    result = fuse(state)

    assert result.verdict is Verdict.AUTO_APPROVE
    assert not any("replacement-only under RET-ELEC" in line for line in result.justification_trail)


def test_image_mismatch_escalates_but_never_rejects_on_its_own() -> None:
    state = _state()
    state.image_check = {"mismatch": "different_item", "confidence": 0.91, "note": "Blue shirt, not the ordered kurta."}

    result = fuse(state)

    assert result.verdict is Verdict.ESCALATE
    assert any("image check: returned item does not match" in line for line in result.justification_trail)


def test_wrong_item_received_good_account_is_protected_not_rejected() -> None:
    # Warehouse mis-pick: an honest customer received a different item and returns
    # it. The image flags a mismatch, but with a clean account and low risk the
    # system must ESCALATE for human confirmation — never auto-reject an honest
    # customer on the image alone (a mismatch is not the customer's fault).
    state = _state(order_value=3_000, risk_score=0.12, return_ratio=0.05, prior_flags=0)
    state.request.reason_text = "I received a completely different item than what I ordered."
    state.image_check = {"mismatch": "different_item", "confidence": 0.90, "note": "Returned item is a different product."}

    result = fuse(state)

    assert result.verdict is Verdict.ESCALATE
    assert result.verdict is not Verdict.AUTO_REJECT


def test_image_mismatch_with_independent_risk_rejects() -> None:
    state = _state(risk_score=0.60, return_ratio=0.65, prior_flags=1)
    state.image_check = {"mismatch": "colour", "confidence": 0.92, "note": "Clearly blue rather than red."}

    result = fuse(state)

    assert result.verdict is Verdict.AUTO_REJECT
    assert any("paired with independent" in line for line in result.justification_trail)


def test_no_image_result_leaves_normal_fusion_unchanged() -> None:
    baseline = fuse(_state())
    no_image_state = _state()
    no_image_state.image_check = {"mismatch": "none", "confidence": 0.0, "note": "No image supplied; image check skipped."}

    result = fuse(no_image_state)

    assert result.verdict is baseline.verdict
    assert result.fused_fraud_confidence == baseline.fused_fraud_confidence
    assert result.justification_trail == baseline.justification_trail
