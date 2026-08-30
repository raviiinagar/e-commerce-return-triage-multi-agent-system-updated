"""One-off: rewrite R000000's return reason to a natural, non-self-incriminating
phrasing. The reason text is NOT a risk-model feature (the model reads behavioural
signals only), so this does not change R000000's Auto-Reject verdict or the eval
scoreboard — it only makes the demo case read like a real customer comment.

Run from the return-triage/ folder with Streamlit stopped:
    python scripts/fix_r000000_reason.py
"""

import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "mock_orders.db"
NEW_REASON = "The size doesn't fit well, I'd like to return these."

con = sqlite3.connect(DB, timeout=30)
try:
    before = con.execute(
        "SELECT reason_text FROM return_requests WHERE return_id='R000000'"
    ).fetchone()[0]
    con.execute(
        "UPDATE return_requests SET reason_text=? WHERE return_id='R000000'",
        (NEW_REASON,),
    )
    con.commit()
    after = con.execute(
        "SELECT reason_text FROM return_requests WHERE return_id='R000000'"
    ).fetchone()[0]
    print("OLD:", before)
    print("NEW:", after)
    print("Done. Verdict is unaffected (reason_text is not a model feature).")
finally:
    con.close()
