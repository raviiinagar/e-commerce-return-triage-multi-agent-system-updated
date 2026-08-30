# AGENTS.md — Locked Project Spec (READ FIRST, DO NOT RE-ARCHITECT)

Flipkart GRiD 8.0 · Data Science Track · **Return-Triage Multi-Agent System**

> **STATUS: LOCKED.** The architecture, category windows, clause IDs, thresholds,
> data-generation method, eval criteria, and demo cases below are FINAL and were
> each decided deliberately. **Do NOT "fix", refactor, rename, or re-tune any of
> them without an explicit human instruction.** Several things that may look like
> bugs are intentional design decisions — see §9. If unsure, change nothing.

---

## 1. What the system does
Adjudicates e-commerce return requests into **Auto-Approve / Auto-Reject / Escalate**
with a fully grounded justification trail. One brain — `orchestrator.graph.adjudicate()`
— is called by the Streamlit dashboard, the FastAPI service, and the batch runner.

## 2. Architecture (matches the brief; do not change)
Deterministic policy gate → **parallel** agents (Data · Risk · Text · Policy-RAG · Image)
→ Fusion → Verdict.
- **Data agent** (`agents/data_agent.py`) — behavioral features from SQLite / request.
- **Risk agent** (`agents/risk_agent.py`) — **calibrated XGBoost**, trained on clear
  cases only (Fraud vs Legitimate); Borderline scored at inference.
- **Text agent** (`agents/text_agent.py`) — Gemini; flags implausible/contradictory/sarcastic.
- **Policy-RAG agent** (`agents/policy_rag_agent.py`) — Chroma retrieval + Gemini
  compliance judgment (real RAG).
- **Image agent** (`agents/image_agent.py`) — optional; **detect-and-escalate only**.
- **Fusion** (`orchestrator/fusion.py`) — confidence + documented overrides + trail.
Orchestrated with **LangGraph**. Stack: Python, XGBoost, Gemini, Chroma +
sentence-transformers, FastAPI, Streamlit, SQLite. **All PDF-suggested components present.**

## 3. LOCKED configuration — do not edit these values
Return windows are grounded in Flipkart's public Returns Policy:

| Category | Window | Clause ID | Returnable |
|---|---|---|---|
| electronics / mobiles | **7 days** | `RET-ELEC` | yes (replacement) |
| apparel / footwear (lifestyle) | **10 days** | `RET-LIFE` | yes (refund/replace/exchange) |
| beauty / personal care | **7 days**, condition-dependent (sealed) | `RET-COND` | yes if sealed |
| innerwear / hygiene | — | `RET-NR-HYG` | **non-returnable** |
| grocery / perishable | — | `RET-NR-PER` | **non-returnable** |

These live in FOUR coupled places that must stay consistent: `data/policies/*.md`,
`data/policies/clause_index.json`, `CATEGORIES` in `data/generate_synthetic.py`,
`windows` map in `orchestrator/fusion.py`, and the `CATEGORY_WINDOW_DAYS` maps in
`agents/risk_agent.py` + `agents/data_agent.py`. **Change all or none.**

Fusion thresholds (`common/config.py`): approve `< 0.30`, reject `> 0.70`, escalate
between; serial-returner protection at `0.50` ratio; trust age `90` days;
`LATENCY_BUDGET_SECONDS = 12` (SLA for two sequential LLM calls; median ~1.3s). Risk-model feature set includes `return_window_days`
(added so the model learns near-deadline returns).

## 4. The five evaluation criteria (scored in `eval/harness.py`)
1. **Fraud Recall @ FPR ≤5%** — `_roc`: max fraud-recall at ≤5% false-positive rate.
2. **Escalation Calibration** — Coverage (escalated/borderline) + Automation
   (correct clear decisions; target **>70%**).
3. **Explainability Faithfulness (0–3)** — `_number_faithfulness`: 0 hallucinated,
   1 partial, 2 grounded, 3 grounded+policy-cited. **Categorical grounding counts**
   (a non-returnable reject citing clause+category scores 3 — intentional, §9).
4. **RAG Policy Adherence** — `_policy_consistent`: citation matches governing clause
   AND verdict applies it (window / non-returnable / sealed).
5. **Orchestration Reliability** — `_reliable`: structured output validates + all agent
   products present + DAG order + latency < budget.
Do not weaken or "simplify" these scorers.

## 5. Data (see `docs/design/DATASETS.md`)
6,000 labeled synthetic returns (Legitimate/Fraud/Borderline), **20% stratified
holdout** (200-case LLM-scored subsample to bound cost), 60-case adversarial probe
(5 failure modes), 36-case escalation set. Generation is **rule-based sampling +
pre-authored tone-varied reason bank** — deliberately NOT live per-row LLM (for
reproducibility, no leakage, no circularity). Fraud archetypes match the brief:
wardrobing (high-value, event-adjacent, doesn't-fit, **first return**), empty-box
(scan confirmed, old account, vague), serial (ratio >0.40). **Do not switch to
LLM-generated data or change archetype signatures.**

## 6. Demo cases (README §Custom test cases) — expected verdicts
| ID | Category / day | Expected | Driver |
|---|---|---|---|
| DEMO-001 | electronics, day 4 | Escalate | empty-box override (robust) |
| DEMO-002 | apparel, day 3 | Auto-Approve | low risk score |
| DEMO-003 | beauty, day 5 | Escalate | contradiction + condition |
| DEMO-OCC-01 | apparel wedding, day 2 | Escalate | occasion override + model |
| DEMO-LATE-02 | electronics, day 2→**7** | Approve→Escalate | last-day override (robust flip) |
| DEMO-IMG-01 | apparel + mismatch image | Escalate | image override (needs key) |
| DEMO-WRONG-01 | apparel + mismatch image, good acct | Escalate | image override, protects honest customer |
Override-driven cases are deterministic; DEMO-002/003 depend on the retrained model.
The four DB-ID demos at the top of the README (R000000 etc.) must be **re-verified
after any data regen** — they point to rows that shift.

## 7. Datasets suggested by the brief
IEEE-CIS, PaySim, Home Credit — all **payment/credit** fraud, not return fraud; used
only as **scale benchmarks** (`benchmarks/`), never to train the return model. See `docs/design/DATASETS.md`.

## 8. Rebuild & run (only when data/model/policy changes)
```powershell
python data\generate_synthetic.py --n 6000 --seed 42
python -m agents.risk_agent --train
python -m agents.policy_rag_agent --build-index
Remove-Item -Recurse -Force eval\cache\*
python -m eval.harness --sample 200            # LLM calls; free key first
python eval\prune_failed_cache.py              # then re-run to fill rate-limited cases (paid key)
pytest -q
```
`.env`: `GEMINI_MODEL=gemini-3.1-flash-lite` + `GEMINI_API_KEY`. `.env` is NEVER committed.
Eval re-applies fusion on cache, so config/threshold changes re-score WITHOUT new LLM calls.

## 9. Intentional decisions — DO NOT "fix" these
- **Image never auto-rejects on its own** — detect gross mismatch → Escalate; reject
  only when stacked with independent account/risk. A mismatch may be a legit mis-pick.
- **Empty-box on a confirmed delivery always Escalates** (any account) — contested
  dispute, routed to a human, never auto-decided in either direction.
- **Last-day / occasion escalation are deterministic fusion rules** AND the model also
  sees `return_window_days`. Both intentional; keep both.
- **Electronics are replacement-only:** an in-window non-defect / non-DOA / non-wrong-item
  claim escalates to brand-service-centre review deterministically (never auto-rejects); the
  evaluation scorer applies the same rule to keep ground truth consistent.
- **Faithfulness credits categorical grounding** (clause + category = level 3).
- **Beauty is condition-dependent 7-day** (real Flipkart personal-care is shorter; this
  is a deliberate modeling choice for the sealed-condition escalation showcase).
- **Grocery/innerwear non-returnable** is a deliberate simplification.
- **Policy corpus is modeled on Flipkart's public policy** (not scraped verbatim); the
  "mock" label was intentionally removed after grounding.
- **`escalation_dossier`** is the internal field name; UI displays "reviewer summary".
- **Synthetic data is offline/rule-based** — not a shortcut; see §5.
- **Policy-RAG judgment is advisory/explanatory, not verdict-driving.** The auto-verdict
  comes from the deterministic gate + risk model + fusion overrides (for reliability and
  reproducibility); the RAG's compliant/violation reasoning is shown for transparency and
  attached to the reviewer summary on escalations. So on nuanced cases (e.g. an electronics
  change-of-mind return) the RAG may read "violation" while the deterministic verdict is
  Auto-Approve — this is intentional, not a bug. Feeding RAG verdicts into fusion would add
  LLM non-determinism to the auto-decision and is deliberately avoided.

## 10. If you (an agent) are asked to change something
Confirm it does not contradict §3, §4, §5, or §9. If it touches windows/policy, update
ALL coupled locations (§3) and re-run §8. If it changes verdict logic, keep the eval
scorers intact and re-verify the scoreboard. When in doubt, ask the human first.
