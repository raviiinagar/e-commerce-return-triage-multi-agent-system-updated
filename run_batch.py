"""Run a bounded SQLite batch through the Phase 1b adjudication skeleton."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from common.schemas import AccountInput, OrderInput, ReturnRequest
from orchestrator.graph import adjudicate


PROJECT_ROOT = Path(__file__).resolve().parent
DATABASE_PATH = PROJECT_ROOT / "data" / "mock_orders.db"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

_REQUEST_JOIN_QUERY = """
    SELECT rr.return_id, rr.reason_text, rr.image_ref, rr.days_since_delivery,
           o.order_id, o.sku, o.category, o.order_value, o.order_date,
           o.delivery_scan_confirmed, o.event_adjacent,
           a.account_id, a.account_age_days, a.total_orders, a.total_returns,
           a.return_to_order_ratio, a.prior_fraud_flags, a.trust_tier
    FROM return_requests rr
    JOIN orders o ON o.order_id = rr.order_id
    JOIN accounts a ON a.account_id = o.account_id
"""


def _request_from_row(row: tuple[object, ...]) -> ReturnRequest:
    """Build the shared API/batch request contract from one SQLite join row."""
    return ReturnRequest(
        return_id=row[0],
        reason_text=row[1],
        image_ref=row[2],
        order=OrderInput(
            order_id=row[4], sku=row[5], category=row[6], order_value=row[7],
            order_date=row[8], delivery_scan_confirmed=bool(row[9]),
            event_adjacent=bool(row[10]), days_since_delivery=row[3],
        ),
        account=AccountInput(
            account_id=row[11], account_age_days=row[12], total_orders=row[13],
            total_returns=row[14], return_to_order_ratio=row[15],
            prior_fraud_flags=row[16], trust_tier=row[17],
        ),
    )


def load_requests(limit: int) -> list[ReturnRequest]:
    """Load the first ``limit`` request/order/account joins from the mock database."""
    query = _REQUEST_JOIN_QUERY + " ORDER BY rr.return_id LIMIT ?"
    with sqlite3.connect(DATABASE_PATH) as connection:
        rows = connection.execute(query, (limit,)).fetchall()

    return [_request_from_row(row) for row in rows]


def load_request(return_id: str) -> ReturnRequest | None:
    """Load one return request using the same order/account join as the batch runner."""
    query = _REQUEST_JOIN_QUERY + " WHERE rr.return_id = ?"
    with sqlite3.connect(DATABASE_PATH) as connection:
        row = connection.execute(query, (return_id,)).fetchone()
    return _request_from_row(row) if row is not None else None


def run_batch(limit: int) -> int:
    """Write one schema-validated JSON result per request and return its count."""
    OUTPUT_DIR.mkdir(exist_ok=True)
    requests = load_requests(limit)
    for request in requests:
        output = adjudicate(request)
        # Re-validate at the persistence boundary before writing JSON.
        output = output.__class__.model_validate(output.model_dump())
        output_path = OUTPUT_DIR / f"{request.return_id}.json"
        output_path.write_text(output.model_dump_json(indent=2), encoding="utf-8")
    return len(requests)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run stub adjudications from mock_orders.db")
    parser.add_argument("--limit", "-n", type=int, default=10, help="number of rows to process")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be at least 1")
    count = run_batch(args.limit)
    print(f"Success: {count}/{count} outputs validated and written to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
