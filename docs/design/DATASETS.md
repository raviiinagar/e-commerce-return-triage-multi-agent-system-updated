# Datasets — Suggested Sources and How We Use Them

Flipkart GRiD 8.0 · Data Science Track · Return-Triage System

The brief suggests three public datasets — **IEEE-CIS Fraud Detection**, **PaySim
Synthetic Financial**, and **Home Credit Default Risk**. This note records that we
reviewed all three, explains why none can be the *primary* training data for a
**return-fraud** system, and shows how we still put them to work.

## The core constraint: return fraud has no public dataset

All three suggested datasets are **financial-domain** sources — card-payment fraud,
mobile-money transfer fraud, and loan-default risk. Return fraud is a different
problem: the decisive signals are the **return reason text**, the **return-to-order
ratio**, **days since delivery vs. the policy window**, **event-adjacency**
(wardrobing), **delivery-scan confirmation**, and **prior return flags**. None of
the suggested datasets contain these fields, so none can directly train a return
adjudicator. This is expected — there is no public return-fraud dataset, which is
exactly why the brief also instructs teams to **generate synthetic return data**.

Accordingly, the product is trained on a purpose-built, 6,000-row labeled synthetic
return set (see `data/generate_synthetic.py`) with the correct return features, and
a policy RAG corpus modeled on Flipkart's public Returns Policy.

## Synthetic return data — method and fraud-pattern coverage

We generate **6,000** labeled mock returns (3 classes: Legitimate / Fraud /
Borderline), with a **20% stratified holdout** (stratified by class × fraud
archetype, so class ratio and pattern diversity are preserved). Order/account
metadata is produced by **rule-based statistical sampling** per archetype, and
free-text reasons come from a **pre-authored, tone-varied reason bank** covering
the four required tones — normal, evasive, sarcastic, contradictory.

This is deliberately **not** live per-row LLM generation, for three reasons:
reproducibility (fixed seed → identical data), **no label leakage** (an LLM asked
to write a "fraud" reason would encode the label in the text), and **no
circularity** (the LLM that judges reasons at inference never also authored them,
so the RAG/text scores are earned, not memorized).

The three fraud patterns named in the brief are covered to signature:

| Pattern | Brief signature | Our implementation |
|---|---|---|
| **Wardrobing** | high-value item, event-adjacent purchase, "doesn't fit", **first return** | order_value up to ₹35k, `event_adjacent` ≈ 65–70%, `doesnt_fit`/`changed_mind` reason, **first/near-first return** (`total_returns` 0–1, ratio ≈ 0.06) |
| **Empty-box** | delivery scan exists, high account age, vague reason | `delivery_scan_confirmed = true`, `account_age_days` 400–2500, empty-box reason contradicting the scan |
| **Serial returner** | return-to-order ratio > 40%, many low-review SKUs | `return_to_order_ratio` 0.36–0.78 across many orders (SKU review-count is not modeled — no review data in schema) |

Evaluation sets follow the brief: a 20% stratified holdout (LLM-scored on a
200-case proportional subsample to bound API cost), a 60-case hand-authored
**adversarial probe** spanning all five named failure modes (contradictory signals,
sarcasm, 1-day policy edge, deceptive image, serial-returner-with-legit-claim), and
a 36-case **escalation-quality set** whose ground truth is "should escalate."

## The three suggested datasets, reviewed

| Dataset | Scale | Domain / Target | Fit for *return* triage | How we engage |
|---|---|---|---|---|
| **IEEE-CIS Fraud Detection** | 590,540 rows · 394 features | Card-transaction fraud (`isFraud` ≈ 3.5%) | Indirect — payment features (`TransactionAmt`, `card1–6`, `V1–V339`), no return fields | **Benchmarked** — same XGBoost methodology, **ROC-AUC 0.956** (PR-AUC 0.735) on full 590K (see `benchmarks/`) |
| **PaySim Synthetic Financial** | 6,362,620 rows · 11 cols | Mobile-money transfer fraud (`isFraud` ≈ 0.13%, extreme imbalance) | Indirect — transfer/cash-out features, no return fields | **Benchmarked** — dedicated script (`benchmarks/paysim_benchmark.py`), same methodology + engineered balance-error features |
| **Home Credit Default Risk** | 307,511 rows · 122 features (+6 aux tables) | Loan **default** (`TARGET` ≈ 7.9%) — credit risk, not fraud | Weakest — underwriting problem, behavioral/financial features only | Reviewed — informs calibrated-probability + behavioral-feature methodology |

## What these datasets *do* validate: the risk-scoring backbone

Although the *features* differ, all three share the exact statistical problem our
**risk-scoring agent** solves: **imbalanced binary risk classification with a tunable
decision threshold.** That is the transferable part, and it is where we use them.

- **Same estimator.** Our risk agent (`agents/risk_agent.py`) is a calibrated
  XGBoost classifier. `benchmarks/ieee_cis_benchmark.py` trains the *same* estimator
  family on the 590K-row IEEE-CIS set and reaches **validation ROC-AUC 0.956**;
  `benchmarks/paysim_benchmark.py` reaches **0.9998** on the 6.36M-row PaySim log.
  Lead with IEEE-CIS (0.956) as the meaningful hard-fraud result; PaySim is near-
  separable once balance-reconciliation features are added, so present it as *scale*
  proof (6.4M rows) rather than a difficulty claim. Either way, the methodology is not
  an artifact of our synthetic data — it holds on real, large-scale, imbalanced fraud data.
- **Same imbalance handling.** IEEE-CIS (~3%) and especially PaySim (~0.13%) are
  severely imbalanced, like real return fraud. We address this with
  `scale_pos_weight` and probability **calibration**, so the score is a usable
  probability rather than an arbitrary margin.
- **Same fraud-tolerance mechanism.** Because the model outputs a *calibrated
  probability*, the business can choose its own **fraud tolerance** by moving the
  decision threshold — the "risk-appetite dial" in our dashboard. A low threshold
  catches more fraud at the cost of more false positives (wrongly rejected honest
  customers); a high threshold protects customers at the cost of missed fraud. This
  precision/recall trade-off is identical to the one studied on IEEE-CIS/PaySim, and
  our dashboard makes it interactive and ties it to rupee value.

## How to reproduce the IEEE-CIS benchmark

```powershell
python benchmarks\ieee_cis_benchmark.py            # IEEE-CIS: 590,540 rows
python benchmarks\paysim_benchmark.py              # PaySim: 6,362,620 rows
python benchmarks\paysim_benchmark.py --sample 800000   # faster subsample
```

Each writes a `*_result.json` and prints validation ROC-AUC / PR-AUC. Home Credit
(a loan-default target rather than fraud) can be scored with the same
calibrated-XGBoost recipe by pointing an equivalent loader at its `TARGET` column.

## Summary for reviewers

We followed the recommendation: all three suggested datasets were downloaded and
reviewed, and two (IEEE-CIS and PaySim) were run through our own risk-scoring
pipeline as scale benchmarks. We deliberately do **not** train the return adjudicator on them,
because they are financial-domain data lacking return signals — the responsible
choice is a purpose-built return dataset plus a Flipkart-grounded policy corpus,
with the suggested datasets used to prove the ML backbone generalizes at scale.
