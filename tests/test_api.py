from fastapi.testclient import TestClient

from api import main
from common.schemas import AdjudicationOutput


SAMPLE_REQUEST = {
    "return_id": "R12345",
    "order": {
        "order_id": "O987",
        "sku": "ELEC-778",
        "category": "electronics",
        "order_value": 45000,
        "order_date": "2026-07-20",
        "delivery_scan_confirmed": True,
        "event_adjacent": False,
        "days_since_delivery": 12,
    },
    "account": {
        "account_id": "A55",
        "account_age_days": 14,
        "total_orders": 3,
        "total_returns": 2,
        "return_to_order_ratio": 0.67,
        "prior_fraud_flags": 0,
    },
    "reason_text": "item arrived broken",
    "image_ref": None,
}


def _stub_adjudicate(request):
    return AdjudicationOutput(
        return_id=request.return_id,
        verdict="Escalate",
        risk_score=0.62,
        fused_fraud_confidence=0.58,
        policy_citation={"clause_id": "RET-ELEC", "text": "7-day replacement window for electronics"},
        justification_trail=["Stubbed test adjudication."],
        escalation_dossier="Human review requested.",
        latency_ms=1,
    )


def test_health_returns_ok() -> None:
    response = TestClient(main.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_adjudicate_returns_contract(monkeypatch) -> None:
    monkeypatch.setattr(main, "adjudicate", _stub_adjudicate)

    response = TestClient(main.app).post("/adjudicate", json=SAMPLE_REQUEST)

    assert response.status_code == 200
    output = AdjudicationOutput.model_validate(response.json())
    assert output.verdict.value in {"Auto-Approve", "Auto-Reject", "Escalate"}


def test_post_adjudicate_rejects_malformed_input() -> None:
    response = TestClient(main.app).post("/adjudicate", json={"return_id": "R12345"})

    assert response.status_code == 422
