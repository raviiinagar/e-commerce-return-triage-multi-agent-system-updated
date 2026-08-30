# Demo Plan — Return Triage (GRiD 8.0)

The tight, judge-facing demo. **Five cases, ~6–7 minutes.** Each proves one distinct capability and
together they cover every verdict, the vision agent, and the signature flip. Everything else stays in
the README / runsheet — this page is all you need at the podium.

Live app: **https://return-triage-772989855507.asia-south1.run.app**

---

## Before you present (30 seconds)
- App is open on the **Adjudicate** tab and warm (run one throwaway case so models + RAG are loaded).
- `.env` has the **paid** `GEMINI_API_KEY` — the text and **image** agents need it live.
- `demo_assets/mismatched_blue_shirt.png` is present (used by the image case).
- Paste full JSON into the **Advanced (paste JSON)** box — not the "Return reason" field.
- Keep a **recorded run** open in a tab as Wi-Fi/LLM backup.

---

## Run order

| # | Case | Verdict | ~time | What it proves | How to load |
|---|------|---------|-------|----------------|-------------|
| 1 | `R000000` | **Auto-Reject** | 45s | XGBoost risk model catches wardrobing (high value + event-adjacency) | dropdown |
| 2 | `R000006` | **Escalate** | 45s | Safety-over-speed: won't auto-reject empty-box even at 97% | dropdown |
| 3 | `DEMO-FEST-01` ⭐ | **Escalate** | 60s | The brief's flagship — festival/occasion wardrobing → human | paste JSON |
| 4 | `DEMO-WRONG-01` | **Escalate** | 60s | **The vision agent** — image mismatch, honest customer protected | paste JSON |
| 5 | `DEMO-LATE-02` ⭐ | **Flip** | 90s | Day 2→7 flips Auto-Approve → Escalate on last-day timing | paste JSON (change one field) |

**One line per case (what to say):**
1. "₹28k footwear bought 'for a Christmas event', returned day 1, clean history — the XGBoost model still catches the wardrobing pattern and auto-rejects."
2. "₹49,871 apparel, empty-box claim on a delivery-scanned order. Even at very high confidence it refuses to auto-reject — could be theft or a mis-pick — so it escalates."
3. "₹32k designer outfit bought just before Diwali, returned 3 days later. Spotless account, but a public-calendar signal flags festival-wardrobing → routes to a human, never auto-rejects."
4. "Ordered a red kurta, the return photo is a blue shirt. The vision agent flags a gross mismatch — but the account is clean, so it escalates for a human. It never auto-rejects on the image alone."
5. "Same electronics return, everything identical — I change only the day from 2 to 7, the last day of the window, and the verdict flips to Escalate on timing alone. Deterministic and explainable."

---

## Reserved for Q&A (don't spend a live slot — pull up on demand)
- **`DEMO-SERIAL-01`** — customer returns 62% of orders but has a genuine defect → **Escalate, not reject.**
  Use when asked *"what about false positives on loyal customers?"*
- **Risk-appetite dial** (Business tab) — drag Customer-Friendly ⟷ Fraud-Strict; fraud-caught, FPs,
  automation and ₹ net value move live. Use when asked *"how do you trade precision vs recall?"*

---

## Payloads (paste-ready)

**3 · DEMO-FEST-01**
```json
{"return_id": "DEMO-FEST-01", "order": {"order_id": "O-FEST-01", "sku": "ETHNIC-DIWALI-01", "category": "apparel", "expected_item_description": "designer silk kurta set", "order_value": 32000, "order_date": "2026-10-30", "delivery_scan_confirmed": true, "event_adjacent": true, "occasion_type": "festival_diwali", "days_since_delivery": 3}, "account": {"account_id": "A-FEST-01", "account_age_days": 420, "total_orders": 22, "total_returns": 1, "return_to_order_ratio": 0.05, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "Bought this for Diwali celebrations, but my plans changed and I no longer need it."}
```

**4 · DEMO-WRONG-01** (needs the live key)
```json
{"return_id": "DEMO-WRONG-01", "order": {"order_id": "O-WR-01", "sku": "KURTA-RED", "category": "apparel", "expected_item_description": "bright red cotton kurta", "order_value": 3000, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 3}, "account": {"account_id": "A-WR-01", "account_age_days": 700, "total_orders": 55, "total_returns": 3, "return_to_order_ratio": 0.05, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "I received a completely different item than what I ordered.", "image_path": "demo_assets/mismatched_blue_shirt.png"}
```

**5 · DEMO-LATE-02** — paste with `days_since_delivery: 2` (→ Auto-Approve), then change **only** that field to `7` (→ Escalate)
```json
{"return_id": "DEMO-LATE-02", "order": {"order_id": "O-LATE-02", "sku": "ELEC-400", "category": "electronics", "order_value": 20918.21, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": true, "occasion_type": "general_sale", "days_since_delivery": 2}, "account": {"account_id": "A-LATE-02", "account_age_days": 227, "total_orders": 99, "total_returns": 11, "return_to_order_ratio": 0.111, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "The device arrived with a fault and will not power on."}
```

**Q&A · DEMO-SERIAL-01**
```json
{"return_id": "DEMO-SERIAL-01", "order": {"order_id": "O-SER-01", "sku": "APPA-777", "category": "apparel", "order_value": 3200, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 4}, "account": {"account_id": "A-SER-01", "account_age_days": 500, "total_orders": 50, "total_returns": 31, "return_to_order_ratio": 0.62, "prior_fraud_flags": 0, "trust_tier": "low"}, "reason_text": "The stitching came apart at the seam after the first wear, it is defective."}
```

*(Cases 1 & 2 — `R000000`, `R000006` — load from the order dropdown; no JSON needed.)*
