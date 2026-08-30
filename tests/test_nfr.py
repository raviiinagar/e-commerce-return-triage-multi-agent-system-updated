def test_latency_budget_is_positive() -> None:
    from common.config import LATENCY_BUDGET_SECONDS

    assert LATENCY_BUDGET_SECONDS > 0
