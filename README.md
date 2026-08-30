# Return Triage — Multi-Agent System

Flipkart GRiD 8.0 · Data Science Track. An autonomous, multi-agent system that adjudicates
e-commerce return requests into **Auto-Approve / Auto-Reject / Escalate**, with a fully
auditable reasoning trail.

**One brain, three entry points:** `orchestrator.graph.adjudicate()` runs a case through a
deterministic policy gate → five specialized agents (Data · Risk · Text · Policy-RAG · Image)
→ fusion. It is called by the **Streamlit dashboard** (demo), the **FastAPI service** (API),
and the **batch runner** (bulk).

---

## Requirements at a glance

| Thing | Required? | Details |
|---|---|---|
| **Python** | ✅ Yes | **3.14** (developed/tested on 3.14; `requirements.txt` uses `>=` so pip pulls 3.14-compatible wheels. 3.11–3.13 also work.) |
| **Gemini API key** | ✅ Yes | Free tier works (paid only removes rate limits). The **Text, Policy-RAG, and Image** agents call it. In `.env` set `GEMINI_API_KEY` **and** `GEMINI_MODEL=gemini-3.1-flash-lite` (the old `gemini-2.0-flash` default has been retired). |
| **Database / SQL server** | ❌ No install | Uses **SQLite** — a single local file (`data/mock_orders.db`) **auto-created** by the data-gen script. No MySQL/Postgres, no server, no setup. Standard SQL queries run against that file. |
| **Docker** | ❌ Not required | Only needed for **optional** cloud deployment (Cloud Run). Local dev + demo run with plain Python — Docker plays no part. |
| **Internet** | ✅ For the Text agent | Needed at runtime for Gemini calls (and once to download the local embedding model for RAG). Data generation is fully offline. |

**Python packages** (installed via `requirements.txt`): langgraph, xgboost, scikit-learn, chromadb,
sentence-transformers, google-genai, fastapi, uvicorn, streamlit, pandas, pydantic, altair, python-dotenv, pytest.

## Prerequisites (once)

- **Python 3.14** installed.
- A **Gemini API key** + `GEMINI_MODEL=gemini-3.1-flash-lite` in `.env` (used by the Text, Policy-RAG, and Image agents).
- That's it — no database server and no Docker to run the project locally.

---

## FIRST-TIME SETUP (run these once)

> **Clone-and-run.** The built artifacts are **committed to the repo** — `data/mock_orders.db`,
> `data/returns.csv`, `models/risk_model.pkl`, `chroma/` (RAG index), and the whole
> `eval/cache/` + `eval/latest_scoreboard.json`. So a teammate does **NOT** need to regenerate
> data, retrain, rebuild the index, or re-run the eval. Just do steps 1–2 below and launch the
> dashboard. **Step 3 is OPTIONAL** — only run it if you deliberately change the data, model, or policy.

From the repo root, in a terminal:

```powershell
# 1. Virtual environment + dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# 2. API key + model
copy .env.example .env                 # then edit .env:
#      GEMINI_API_KEY=your_key
#      GEMINI_MODEL=gemini-3.1-flash-lite     # 2.0-flash is retired; use a current flash model

# 3. (OPTIONAL — artifacts are already committed) Rebuild data + model + policy index.
#    Run ONLY if you change the data, the model, or the policy docs.
python data\generate_synthetic.py --n 6000 --seed 42   # -> data\mock_orders.db + data\returns.csv (no API used)
python -m agents.risk_agent --train                     # -> models\risk_model.pkl
python -m agents.policy_rag_agent --build-index          # -> chroma\ (policy vector index)
```

The four artifacts (`mock_orders.db`, `returns.csv`, `models/risk_model.pkl`, `chroma/`) ship in
the repo, so **you never need step 3 for a normal run** — only if you change the data/model/policy.

> Note: SQLite can't write onto a synced/network folder (OneDrive, network drive). Run inside a
> normal local clone. If `generate_synthetic.py` errors on write, move the repo to a local path.

---

## EVERY TIME AFTER THAT (day-to-day)

Just activate the environment and launch what you need — **no rebuilding**:

```powershell
.\.venv\Scripts\Activate.ps1

# The reviewer dashboard (main demo):
streamlit run ui\app.py                 # opens http://localhost:8501

# OR the HTTP API:
uvicorn api.main:app --port 8000        # docs playground at http://localhost:8000/docs

# OR a bulk batch run:
python run_batch.py -n 50               # writes structured decisions to outputs\
```

To stop any of them: `Ctrl+C` in that terminal.

---

## Re-running the evaluation (NOT needed for a normal run)

The eval cache and `eval/latest_scoreboard.json` are **committed**, so you can view the scoreboard
in the dashboard (Metrics & Risk Dial tab) without running anything. Re-run only if you change
agent/fusion logic or the data.

```powershell
python -m eval.harness --sample 200     # writes eval\latest_scoreboard.json
```

- Re-running reuses the cache and only re-applies fusion — **instant and no API cost** — so
  threshold/fusion changes (`common/config.py`) re-score for free.
- If you change an **agent's output**, clear the cache first (`Remove-Item -Recurse -Force eval\cache\*`);
  that first rebuild makes ~150 live Gemini calls (the other ~50 of 200 are deterministic gate-rejects
  that never call the LLM).
- **Filling rate-limited cases (free key):** if `successful LLM` comes back low, run
  `python eval\prune_failed_cache.py` (deletes only the fallback cases) then re-run the harness — it
  re-scores just those. Swap a paid key into `.env` (keep `GEMINI_MODEL=gemini-3.1-flash-lite`) to fill
  everything in one pass.

## Scale benchmarks (optional — not part of the core system)

`benchmarks/` proves the same XGBoost methodology holds on the large public fraud datasets the brief
suggests (IEEE-CIS ROC-AUC ≈0.96, PaySim ≈1.00). These are **standalone** and don't touch the return
pipeline. The Kaggle CSVs are **huge and NOT included in the repo** — download them separately into a
`../kaggle` folder only if you want to reproduce the benchmarks. See [`DATASETS.md`](docs/design/DATASETS.md) and `benchmarks/README.md`.

```powershell
python benchmarks\ieee_cis_benchmark.py     # needs ../kaggle/train_transaction.csv
python benchmarks\paysim_benchmark.py       # needs ../kaggle/Synthetic Financial Datasets/PS_*.csv
```

---

## Demo cases (ready-to-click return IDs)

In the **Review a Return** tab, select these to show all three verdicts:

| Verdict | Return ID | Story |
|---|---|---|
| **Auto-Reject** (fraud) | `R000000` | Wardrobing — ₹28k footwear bought "for a Christmas event", returned on day 1 as a first return (ratio 0). The risk model catches the high-value + event pattern behind a clean history. |
| **Auto-Approve** (legit) | `R000073` | Genuine — ₹1,666 footwear, "fits awkwardly, sleeves too long", low return ratio (0.06), well within window. Near-zero risk → approved. |
| **Escalate** (empty-box) | `R000006` | ₹49,871 apparel, sarcastic "invisible product edition" empty-box claim on a **confirmed delivery** → routed to a human (empty-box override). |

> These are live rows in `mock_orders.db` and can shift if the data is regenerated; re-verify after any regen (see AGENTS.md §6).

## Custom test cases (paste into the "Advanced" box)

To demo a **brand-new case** not in the database, expand **Advanced — paste a full ReturnRequest JSON**
in the Review a Return tab, paste one of the strings below, and click Analyze & Decide. The system uses
the facts carried in the JSON directly (exactly like a live production API call). Click **Clear pasted JSON**
to return to the dropdown.

**A) Expected Auto-Reject / Escalate — empty-box fraud, new risky account:**
```json
{"return_id": "DEMO-001", "order": {"order_id": "O1", "sku": "ELEC-500", "category": "electronics", "order_value": 45000, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 4}, "account": {"account_id": "A1", "account_age_days": 25, "total_orders": 3, "total_returns": 2, "return_to_order_ratio": 0.67, "prior_fraud_flags": 1, "trust_tier": "low"}, "reason_text": "the box was empty, nothing was inside"}
```

**B) Expected Auto-Approve — clean, genuine return:**
```json
{"return_id": "DEMO-002", "order": {"order_id": "O2", "sku": "APPA-210", "category": "apparel", "order_value": 899, "order_date": "2026-07-15", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 3}, "account": {"account_id": "A2", "account_age_days": 640, "total_orders": 40, "total_returns": 5, "return_to_order_ratio": 0.12, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "The size is too small, it doesn't fit."}
```

**C) Expected Escalate — contradictory reason on a beauty item:**
```json
{"return_id": "DEMO-003", "order": {"order_id": "O3", "sku": "BEAU-100", "category": "beauty", "order_value": 2500, "order_date": "2026-07-22", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 5}, "account": {"account_id": "A3", "account_age_days": 300, "total_orders": 15, "total_returns": 4, "return_to_order_ratio": 0.27, "prior_fraud_flags": 0, "trust_tier": "medium"}, "reason_text": "I've been using it every day but it arrived broken lol"}
```

**D) Expected Escalate — Independence Day occasion wardrobing (calendar-grounded):**
```json
{"return_id": "DEMO-AUG15-01", "order": {"order_id": "O-AUG15-01", "sku": "ETHNIC-AUG15-01", "category": "apparel", "order_value": 12500, "order_date": "2026-08-08", "delivery_scan_confirmed": true, "event_adjacent": true, "occasion_type": "independence_day_sale", "days_since_delivery": 3}, "account": {"account_id": "A-AUG15-01", "account_age_days": 500, "total_orders": 30, "total_returns": 2, "return_to_order_ratio": 0.07, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "Bought this festive kurta for my school's Independence Day function, but I no longer need it."}
```

**D2) ⭐ Expected Escalate — FESTIVAL wardrobing (Diwali; the brief's flagship scenario):**
```json
{"return_id": "DEMO-FEST-01", "order": {"order_id": "O-FEST-01", "sku": "ETHNIC-DIWALI-01", "category": "apparel", "expected_item_description": "designer silk kurta set", "order_value": 32000, "order_date": "2026-10-30", "delivery_scan_confirmed": true, "event_adjacent": true, "occasion_type": "festival_diwali", "days_since_delivery": 3}, "account": {"account_id": "A-FEST-01", "account_age_days": 420, "total_orders": 22, "total_returns": 1, "return_to_order_ratio": 0.05, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "Bought this for Diwali celebrations, but my plans changed and I no longer need it."}
```

**E) Signature flip — use the same JSON twice: `days_since_delivery: 2` should Auto-Approve; change only it to `7` (last day of the electronics window) for Escalate:**
```json
{"return_id": "DEMO-LATE-02", "order": {"order_id": "O-LATE-02", "sku": "ELEC-400", "category": "electronics", "order_value": 20918.21, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": true, "occasion_type": "general_sale", "days_since_delivery": 7}, "account": {"account_id": "A-LATE-02", "account_age_days": 227, "total_orders": 99, "total_returns": 11, "return_to_order_ratio": 0.111, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "The device arrived with a fault and will not power on."}
```

**E2) Expected Escalate — electronics functional complaint routes to the brand service centre:**
```json
{"return_id": "DEMO-ELEC-SVC-01", "order": {"order_id": "O-ELEC-SVC-01", "sku": "PHONE-24999", "category": "electronics", "order_value": 24999, "order_date": "2026-08-01", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 3}, "account": {"account_id": "A-ELEC-SVC-01", "account_age_days": 500, "total_orders": 30, "total_returns": 2, "return_to_order_ratio": 0.07, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "the phone keeps hanging and apps crash, I want to return it."}
```

**E3) Expected Auto-Approve — electronics DOA claim is eligible for replacement:**
```json
{"return_id": "DEMO-ELEC-DOA-01", "order": {"order_id": "O-ELEC-DOA-01", "sku": "PHONE-24999", "category": "electronics", "order_value": 24999, "order_date": "2026-08-01", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 3}, "account": {"account_id": "A-ELEC-DOA-01", "account_age_days": 500, "total_orders": 30, "total_returns": 2, "return_to_order_ratio": 0.07, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "dead on arrival, it won't power on."}
```

**F) Expected Escalate — gross image mismatch (requires `GEMINI_API_KEY`):**
```json
{"return_id": "DEMO-IMG-01", "order": {"order_id": "O-IMG-01", "sku": "KURTA-RED", "category": "apparel", "expected_item_description": "bright red cotton kurta", "order_value": 5000, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 2}, "account": {"account_id": "A-IMG-01", "account_age_days": 650, "total_orders": 40, "total_returns": 2, "return_to_order_ratio": 0.05, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "The item does not fit.", "image_path": "demo_assets/mismatched_blue_shirt.png"}
```

The image demo detects an obvious mismatch and escalates it for review. It does not auto-reject unless it also sees independent account/risk evidence.

**G) Expected Escalate — "wrong item received" (legitimate customer, protected):**
```json
{"return_id": "DEMO-WRONG-01", "order": {"order_id": "O-WR-01", "sku": "KURTA-RED", "category": "apparel", "expected_item_description": "bright red cotton kurta", "order_value": 3000, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 3}, "account": {"account_id": "A-WR-01", "account_age_days": 700, "total_orders": 55, "total_returns": 3, "return_to_order_ratio": 0.05, "prior_fraud_flags": 0, "trust_tier": "high"}, "reason_text": "I received a completely different item than what I ordered.", "image_path": "demo_assets/mismatched_blue_shirt.png"}
```

This is the honest counterpart to (F): a warehouse mis-pick returned by a genuine, long-standing customer. The image flags a mismatch, but because the account is clean the system **escalates for a human to confirm the mis-pick — it never auto-rejects an honest customer on the image alone** (the mismatch isn't their fault). It demonstrates that the same image signal protects good customers instead of punishing them.

**H) ⭐ Expected Escalate — serial returner with a GENUINE claim (fairness):**
```json
{"return_id": "DEMO-SERIAL-01", "order": {"order_id": "O-SER-01", "sku": "APPA-777", "category": "apparel", "order_value": 3200, "order_date": "2026-07-20", "delivery_scan_confirmed": true, "event_adjacent": false, "days_since_delivery": 4}, "account": {"account_id": "A-SER-01", "account_age_days": 500, "total_orders": 50, "total_returns": 31, "return_to_order_ratio": 0.62, "prior_fraud_flags": 0, "trust_tier": "low"}, "reason_text": "The stitching came apart at the seam after the first wear, it is defective."}
```

A customer who returns **62% of orders** — a blunt rule would auto-reject them. But their *current* claim is a plausible defect, so the system **escalates rather than punish loyalty on history alone**: *"return_to_order_ratio = 0.62 (> 0.50), but the current claim is otherwise plausible; history alone cannot auto-reject."* This is the precision/recall **fairness** the brief highlights.

> Occasion signals are calendar-derived from the public event calendar plus product category (not the customer's private diary); only high-value occasion returns are flagged.

> Verdicts can vary slightly — the risk model and LLM Text agent evaluate the exact numbers and wording,
> which is the point. Tweak a value or the reason and watch the decision shift.

---

## Deployment (optional — local demo is sufficient)

**Docker / Cloud Run** (Pattern B — one Streamlit service importing the orchestrator):
```powershell
docker build -t triage .
docker run -e GEMINI_API_KEY=your_key -p 8080:8080 triage      # http://localhost:8080
# Cloud Run:
gcloud run deploy triage --source . --region us-central1 --set-env-vars GEMINI_API_KEY=your_key --min-instances 1 --allow-unauthenticated
```
`.env` is excluded from the image via `.dockerignore` — pass the key at runtime.

---

## Tests

```powershell
pytest                                  # unit + API + fusion + NFR tests
```

## Key decisions (see [`DESIGN.md`](docs/design/DESIGN.md) for full detail)

- **Labels vs verdicts:** `Legitimate / Fraud / Borderline` is scoring-only ground truth; the system outputs `Auto-Approve / Auto-Reject / Escalate`.
- **Fusion thresholds (`common/config.py`):** approve `< 0.30`, reject `> 0.70`, escalate between; serial-returner protection at `0.50` ratio. Tuned in DESIGN §8.6.
- **Risk model trains on clear cases only** (Fraud vs Legitimate); Borderline is scored at inference and routed by the fusion overrides.
- Deliverables: working pipeline, justification log, `PERFORMANCE` via `eval/harness.py`, and [`FAILURE_ANALYSIS.docx`](docs/submission/FAILURE_ANALYSIS.docx).
