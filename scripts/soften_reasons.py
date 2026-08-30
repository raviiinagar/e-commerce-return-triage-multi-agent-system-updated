"""Soften self-incriminating 'occasion cancelled' return reasons across ALL sources.

Why: a real wardrober never confesses ("bought it for an event that got cancelled").
The reason text is NOT a risk-model feature (the model reads behavioural signals only),
so this changes NO verdicts and does NOT move the eval scoreboard — it only makes the
demo/data read like natural customer comments.

Fixes three sources so they stay consistent:
  1) data/mock_orders.db   -> what the dashboard "Review a Return" dropdown reads
  2) data/returns.csv      -> what the eval harness + other tabs read
  3) data/reason_bank.json -> so it never comes back on a future regen

Run from the return-triage/ folder with Streamlit STOPPED (so the DB isn't locked):
    python scripts/soften_reasons.py
"""

import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "mock_orders.db"
CSV = ROOT / "data" / "returns.csv"
BANK = ROOT / "data" / "reason_bank.json"

# Old self-incriminating phrasings -> natural, occasion-neutral replacements.
REPLACEMENTS = {
    "Bought it for an event that got cancelled, returning.":
        "I ended up not needing this, so I'm returning it.",
    "The wedding got postponed and this outfit is no longer needed.":
        "This outfit didn't work out for me, returning it.",
    "This was for a Christmas event that did not go ahead, returning it.":
        "It's not quite what I expected, I'd like to return it.",
}
# R000000 (the demo Auto-Reject case) gets a clean 'doesn't fit' comment specifically.
R000000_REASON = "The size doesn't fit well, I'd like to return these."


def fix_db() -> None:
    con = sqlite3.connect(DB, timeout=30)
    try:
        n = 0
        for old, new in REPLACEMENTS.items():
            cur = con.execute(
                "UPDATE return_requests SET reason_text=? WHERE reason_text=?", (new, old)
            )
            n += cur.rowcount
        con.execute(
            "UPDATE return_requests SET reason_text=? WHERE return_id='R000000'",
            (R000000_REASON,),
        )
        con.commit()
        left = con.execute(
            "SELECT COUNT(*) FROM return_requests WHERE reason_text LIKE '%did not go ahead%' "
            "OR reason_text LIKE '%got postponed%' OR reason_text LIKE '%got cancelled%'"
        ).fetchone()[0]
        print(f"[db ] rows softened: {n:>4} | remaining self-incriminating: {left}")
    finally:
        con.close()


def fix_csv() -> None:
    import csv

    rows = list(csv.DictReader(open(CSV, encoding="utf-8")))
    fields = rows[0].keys()
    n = 0
    for r in rows:
        if r["reason_text"] in REPLACEMENTS:
            r["reason_text"] = REPLACEMENTS[r["reason_text"]]
            n += 1
        if r["return_id"] == "R000000":
            r["reason_text"] = R000000_REASON
    with open(CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fields))
        w.writeheader()
        w.writerows(rows)
    print(f"[csv] rows softened: {n:>4} | total rows: {len(rows)}")


def fix_bank() -> None:
    bank = json.load(open(BANK, encoding="utf-8"))
    changed = 0

    def walk(o):
        nonlocal changed
        if isinstance(o, list):
            for i, v in enumerate(o):
                if isinstance(v, str) and v in REPLACEMENTS:
                    o[i] = REPLACEMENTS[v]
                    changed += 1
                else:
                    walk(v)
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)

    walk(bank)
    json.dump(bank, open(BANK, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"[bank] strings replaced: {changed}")


if __name__ == "__main__":
    fix_db()
    fix_csv()
    fix_bank()
    print("Done. Restart Streamlit; verdicts and the scoreboard are unchanged.")
