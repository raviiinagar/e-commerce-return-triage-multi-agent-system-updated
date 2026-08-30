"""
generate_synthetic.py — Flipkart GRiD 8.0 Return Triage
Builds a labeled synthetic dataset of return requests. NO live LLM/API:
free-text reasons are sampled from the pre-authored reason_bank.json.

Outputs:
  data/mock_orders.db   (SQLite: accounts, orders, return_requests)
  data/returns.csv      (flat, denormalized — convenient for the risk model / EDA)

Usage:
  python generate_synthetic.py --n 6000 --seed 42
"""
import argparse, csv, json, os, random, sqlite3, uuid
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
BANK_PATH = os.path.join(HERE, "reason_bank.json")
DB_PATH = os.path.join(HERE, "mock_orders.db")
CSV_PATH = os.path.join(HERE, "returns.csv")

# ---- category -> (return_window_days, returnable, policy_clause_id) ----
# Windows grounded in Flipkart's public Returns Policy (Part 1): electronics &
# mobiles = 7-day replacement; lifestyle/apparel/footwear = 10-day; personal care
# modeled as condition-dependent; hygiene/intimate & perishable = non-returnable.
CATEGORIES = {
    "electronics": (7, True, "RET-ELEC"),
    "apparel":     (10, True, "RET-LIFE"),
    "footwear":    (10, True, "RET-LIFE"),
    "beauty":      (7, True, "RET-COND"),      # condition-dependent (sealed)
    "innerwear":   (0,  False, "RET-NR-HYG"),  # non-returnable (hygiene/intimate)
    "grocery":     (0,  False, "RET-NR-PER"),  # non-returnable (perishable)
}
# situations that plausibly apply per category (for realism)
CAT_SITUATIONS = {
    "electronics": ["damaged", "defective", "not_as_described", "wrong_item", "empty_box", "changed_mind"],
    "apparel":     ["doesnt_fit", "not_as_described", "changed_mind", "damaged", "wrong_item"],
    "footwear":    ["doesnt_fit", "not_as_described", "changed_mind", "damaged", "wrong_item"],
    "beauty":      ["not_as_described", "damaged", "changed_mind", "defective", "wrong_item"],
    "innerwear":   ["doesnt_fit", "not_as_described", "changed_mind"],
    "grocery":     ["damaged", "not_as_described", "wrong_item"],
}

# class mix
MIX = {"legit": 0.55, "wardrobing": 0.11, "empty_box": 0.10, "serial_returner": 0.09, "borderline": 0.15}
FRAUD_ARCH = {"wardrobing", "empty_box", "serial_returner"}


def load_bank():
    with open(BANK_PATH, encoding="utf-8") as f:
        return json.load(f)


def pick_reason(bank, situation, tone):
    bucket = bank.get(situation, {})
    reasons = bucket.get(tone) or bucket.get("normal") or ["Returning this item."]
    return random.choice(reasons)


def tone_for(archetype):
    """Fraud leans evasive/sarcastic/contradictory; legit leans normal. Noise included."""
    if archetype == "legit":
        return random.choices(["normal", "evasive"], weights=[0.85, 0.15])[0]
    if archetype == "borderline":
        return random.choices(["normal", "evasive", "sarcastic", "contradictory"], weights=[0.4, 0.3, 0.15, 0.15])[0]
    # fraud archetypes
    return random.choices(["normal", "evasive", "sarcastic", "contradictory"], weights=[0.25, 0.35, 0.2, 0.2])[0]


def jitter(x, frac=0.15):
    return x * (1 + random.uniform(-frac, frac))


def make_case(archetype, today):
    """Return a dict of denormalized fields for one return request."""
    cat = None
    # --- archetype-specific feature generation (with deliberate noise/overlap) ---
    if archetype == "legit":
        cat = random.choice(list(CATEGORIES.keys()))
        window, returnable, clause = CATEGORIES[cat]
        account_age = random.randint(120, 2200)
        total_orders = random.randint(6, 120)
        ratio = round(min(0.45, abs(random.gauss(0.15, 0.11))), 3)  # some legit have high ratios
        prior_flags = random.choices([0, 1], weights=[0.94, 0.06])[0]  # rare stray flags
        order_value = round(jitter(random.choice([500, 900, 1500, 2500, 4000, 8000, 14000, 22000])), 2)  # incl. high-value legit
        event_adjacent = random.random() < 0.18  # legit people buy for events too
        delivery_scan = True
        days_since = random.randint(1, max(1, window - 1)) if returnable else random.randint(1, 5)
        true_nature = "Legitimate"

    elif archetype == "wardrobing":
        cat = random.choice(["apparel", "footwear", "beauty"])
        window, returnable, clause = CATEGORIES[cat]
        account_age = random.randint(30, 900)
        total_orders = random.randint(2, 25)
        ratio = round(min(0.5, abs(random.gauss(0.18, 0.1))), 3)  # looks normal — fraud hides in ratio
        prior_flags = random.choices([0, 1], weights=[0.9, 0.1])[0]  # usually undetected
        order_value = round(jitter(random.choice([3000, 6000, 9000, 14000, 22000, 35000])), 2)  # overlaps legit high
        event_adjacent = random.random() < 0.7  # strong but not perfect signal
        delivery_scan = True
        days_since = random.randint(1, 6)  # returned soon after an event
        true_nature = "Fraud"

    elif archetype == "empty_box":
        cat = random.choice(["electronics", "beauty", "apparel"])
        window, returnable, clause = CATEGORIES[cat]
        account_age = random.randint(400, 2500)  # old account
        total_orders = random.randint(20, 150)
        ratio = round(min(0.45, abs(random.gauss(0.16, 0.1))), 3)
        prior_flags = random.choices([0, 1, 2], weights=[0.82, 0.14, 0.04])[0]  # mostly undetected
        order_value = round(jitter(random.choice([2500, 8000, 15000, 25000, 45000])), 2)  # overlaps lower
        event_adjacent = random.random() < 0.2
        delivery_scan = True  # scan exists -> contradicts "empty box"
        days_since = random.randint(1, max(2, window))
        true_nature = "Fraud"

    elif archetype == "serial_returner":
        cat = random.choice(list(CATEGORIES.keys()))
        window, returnable, clause = CATEGORIES[cat]
        account_age = random.randint(90, 1500)
        total_orders = random.randint(10, 60)
        ratio = round(random.uniform(0.36, 0.78), 3)  # overlaps borderline/legit at the low end
        prior_flags = random.choices([0, 1, 2], weights=[0.5, 0.35, 0.15])[0]  # many not yet flagged
        order_value = round(jitter(random.choice([700, 1200, 2000, 3500, 6000])), 2)
        event_adjacent = random.random() < 0.15
        delivery_scan = True
        days_since = random.randint(1, max(1, window - 1)) if returnable else random.randint(1, 5)
        true_nature = "Fraud"

    else:  # borderline — genuinely ambiguous / mixed signals
        cat = random.choice(list(CATEGORIES.keys()))
        window, returnable, clause = CATEGORIES[cat]
        account_age = random.randint(120, 1800)
        total_orders = random.randint(6, 80)
        ratio = round(random.uniform(0.28, 0.5), 3)  # borderline ratio
        prior_flags = random.choice([0, 1])
        order_value = round(jitter(random.choice([2000, 5000, 9000, 16000])), 2)
        event_adjacent = random.random() < 0.35
        delivery_scan = True
        # borderline often sits at the policy edge: window expired by ~1 day
        if returnable and random.random() < 0.5:
            days_since = window + random.choice([0, 1])
        else:
            days_since = random.randint(1, max(1, window)) if returnable else random.randint(1, 6)
        true_nature = "Borderline"

    total_returns = int(round(ratio * total_orders))
    if archetype == "wardrobing":
        # Brief's wardrobing signature is a FIRST (or near-first) return: the abuse
        # hides behind a clean history, so behaviour looks normal and only the
        # high value + event-adjacency betray it. Force a first/near-first return
        # and recompute the ratio from it.
        total_returns = random.choice([0, 1])
        ratio = round(total_returns / total_orders, 3) if total_orders else 0.0
    # --- situation biased to the archetype's signature, constrained to category ---
    allowed = CAT_SITUATIONS[cat]
    preferred = {
        "wardrobing": ["doesnt_fit", "changed_mind"],   # brief: high-value item, "doesn't fit"
        "empty_box": ["empty_box"],
        "serial_returner": allowed,                       # varied
        "legit": allowed,
        "borderline": allowed,
    }[archetype]
    choices = [s for s in preferred if s in allowed] or allowed
    situation = random.choice(choices)
    if archetype == "empty_box":
        situation = "empty_box"
    tone = tone_for(archetype)

    order_date = today - timedelta(days=days_since + random.randint(0, 3))
    image_ref = None
    if random.random() < 0.25:  # ~25% include an (optional) image
        image_ref = f"img_{uuid.uuid4().hex[:8]}.jpg"

    return {
        "account_age_days": account_age,
        "total_orders": total_orders,
        "total_returns": total_returns,
        "return_to_order_ratio": round(total_returns / total_orders, 3) if total_orders else 0.0,
        "prior_fraud_flags": prior_flags,
        "trust_tier": "high" if account_age > 730 and ratio < 0.2 else ("low" if ratio > 0.4 else "medium"),
        "category": cat,
        "order_value": order_value,
        "order_date": order_date.strftime("%Y-%m-%d"),
        "delivery_scan_confirmed": int(delivery_scan),
        "event_adjacent": int(event_adjacent),
        "days_since_delivery": days_since,
        "reason_situation": situation,
        "reason_tone": tone,
        "image_ref": image_ref,
        "return_window_days": window,
        "returnable": int(returnable),
        "governing_policy_clause_id": clause,
        "fraud_archetype": archetype if archetype in FRAUD_ARCH else "none",
        "true_nature": true_nature,
    }


def _inject_noise(c):
    """Make a case's features misleading relative to its label — realistic ambiguity
    so the classes are NOT perfectly separable (guards against circularity)."""
    if c["true_nature"] == "Fraud":
        # a fraudster who looks clean this time
        c["prior_fraud_flags"] = 0
        c["event_adjacent"] = 0
        c["order_value"] = round(jitter(random.choice([600, 1200, 2500])), 2)
    elif c["true_nature"] == "Legitimate":
        # an honest customer whose signals happen to look risky
        c["event_adjacent"] = 1
        c["order_value"] = round(jitter(random.choice([12000, 20000, 30000])), 2)
        if random.random() < 0.3:
            c["prior_fraud_flags"] = 1
    return c


def _apply_scenario_archetype(c, index, wardrobing_index=0, occasion_index=0):
    """Add small, deterministic demo cohorts without changing the class mix.

    These remain a subset of the existing wardrobing class, preserving the
    original 55/30/15 nature balance and the 8% feature-noise rate.  Scenarios
    are selected from wardrobing cases only, at a fixed cadence.
    """
    c["occasion_type"] = "none"
    c["scenario_archetype"] = "none"
    # Select every eighth wardrobing case, rather than every 29th generated
    # row, so both demo cohorts have useful volume without changing class mix.
    if c["fraud_archetype"] != "wardrobing" or wardrobing_index % 8:
        return c

    scenario_index = wardrobing_index // 8
    if scenario_index % 2 == 0:
        cat = "apparel" if occasion_index % 2 else "footwear"
        window, returnable, clause = CATEGORIES[cat]
        c.update({
            "category": cat,
            # Keep window metadata consistent with the reassigned category so the
            # policy gate / RAG see a coherent clause (RET-LIFE, 10-day window).
            "return_window_days": window,
            "returnable": int(returnable),
            "governing_policy_clause_id": clause,
            "order_value": 28000.0,
            "event_adjacent": 1,
            # Count occasion cases independently of the alternating cohort so
            # all four occasion types rotate through the generated data.
            "occasion_type": ("wedding", "festival_diwali", "christmas", "independence_day_sale")[occasion_index % 4],
            "days_since_delivery": 1 + occasion_index % 4,
            "reason_situation": "occasion_wardrobing",
            "reason_tone": "normal",
            "scenario_archetype": "occasion_wardrober",
        })
    else:
        window, returnable, clause = CATEGORIES["electronics"]
        c.update({
            "category": "electronics",  # RET-ELEC 7-day: day 6/7 is demonstrably near-window
            "return_window_days": window,
            "returnable": int(returnable),
            "governing_policy_clause_id": clause,
            "order_value": 40000.0,
            "event_adjacent": 0,
            "occasion_type": "none",
            "days_since_delivery": 6 + scenario_index % 2,
            "reason_situation": "late_return",
            "reason_tone": "normal",
            "scenario_archetype": "late_return_wardrober",
        })
    return c


def build(n, seed, noise=0.08):
    random.seed(seed)
    bank = load_bank()
    today = datetime(2026, 8, 1)

    archetypes = list(MIX.keys())
    weights = list(MIX.values())

    rows = []
    wardrobing_index = 0
    occasion_index = 0
    for i in range(n):
        arch = random.choices(archetypes, weights=weights)[0]
        c = make_case(arch, today)
        # label noise: a fraction of clear cases get misleading features
        if c["true_nature"] in ("Fraud", "Legitimate") and random.random() < noise:
            c = _inject_noise(c)
        c = _apply_scenario_archetype(c, i, wardrobing_index, occasion_index)
        if arch == "wardrobing":
            if wardrobing_index % 8 == 0 and (wardrobing_index // 8) % 2 == 0:
                occasion_index += 1
            wardrobing_index += 1
        # recompute ratio-derived field if total_returns unaffected (kept as-is)
        c["reason_text"] = pick_reason(bank, c["reason_situation"], c["reason_tone"])
        c["account_id"] = f"A{i:06d}"
        c["order_id"] = f"O{i:06d}"
        c["return_id"] = f"R{i:06d}"
        c["sku"] = f"{c['category'][:4].upper()}-{random.randint(100,999)}"
        rows.append(c)
    return rows


def write_sqlite(rows):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()
    cur.executescript(
        """
        CREATE TABLE accounts(
          account_id TEXT PRIMARY KEY, account_age_days INT, total_orders INT,
          total_returns INT, return_to_order_ratio REAL, prior_fraud_flags INT, trust_tier TEXT);
        CREATE TABLE orders(
          order_id TEXT PRIMARY KEY, account_id TEXT, sku TEXT, category TEXT,
          order_value REAL, order_date TEXT, delivery_scan_confirmed INT, event_adjacent INT,
          occasion_type TEXT DEFAULT 'none');
        CREATE TABLE return_requests(
          return_id TEXT PRIMARY KEY, order_id TEXT, reason_text TEXT, reason_tone TEXT,
          days_since_delivery INT, image_ref TEXT,
          true_nature TEXT, fraud_archetype TEXT, governing_policy_clause_id TEXT,
          scenario_archetype TEXT DEFAULT 'none');
        """
    )
    for r in rows:
        cur.execute("INSERT INTO accounts VALUES (?,?,?,?,?,?,?)",
                    (r["account_id"], r["account_age_days"], r["total_orders"], r["total_returns"],
                     r["return_to_order_ratio"], r["prior_fraud_flags"], r["trust_tier"]))
        cur.execute("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?)",
                    (r["order_id"], r["account_id"], r["sku"], r["category"], r["order_value"],
                     r["order_date"], r["delivery_scan_confirmed"], r["event_adjacent"], r["occasion_type"]))
        cur.execute("INSERT INTO return_requests VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (r["return_id"], r["order_id"], r["reason_text"], r["reason_tone"],
                     r["days_since_delivery"], r["image_ref"], r["true_nature"],
                     r["fraud_archetype"], r["governing_policy_clause_id"], r["scenario_archetype"]))
    con.commit()
    con.close()


def write_csv(rows):
    cols = ["return_id", "account_id", "order_id", "category", "sku", "order_value", "order_date",
            "account_age_days", "total_orders", "total_returns", "return_to_order_ratio",
            "prior_fraud_flags", "trust_tier", "delivery_scan_confirmed", "event_adjacent",
            "occasion_type", "days_since_delivery", "return_window_days", "returnable", "image_ref",
            "reason_tone", "reason_situation", "reason_text",
            "governing_policy_clause_id", "fraud_archetype", "scenario_archetype", "true_nature"]
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in cols})


def summarize(rows):
    from collections import Counter
    nat = Counter(r["true_nature"] for r in rows)
    arch = Counter(r["fraud_archetype"] for r in rows)
    tone = Counter(r["reason_tone"] for r in rows)
    print(f"Generated {len(rows)} rows")
    print("  nature   :", dict(nat))
    print("  archetype:", dict(arch))
    print("  tone     :", dict(tone))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=6000)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    rows = build(args.n, args.seed)
    write_sqlite(rows)
    write_csv(rows)
    summarize(rows)
    print(f"  -> {DB_PATH}")
    print(f"  -> {CSV_PATH}")
