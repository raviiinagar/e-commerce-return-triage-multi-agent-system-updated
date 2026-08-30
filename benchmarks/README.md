# Benchmarks — supplementary, not part of the return system

## IEEE-CIS scale benchmark

The GRiD 8.0 brief suggests three large public fraud datasets (IEEE-CIS, PaySim,
Home Credit). These are **payment/credit fraud** datasets — their features
(`TransactionAmt`, `card1–6`, `V1–V339`, …) do **not** map to *return* triage
(there is no return reason, return-to-order ratio, or delivery history). No public
**return-fraud** dataset exists, which is why the return system trains on a
purpose-built synthetic return set with the right features.

This benchmark exists to answer one question: **does our XGBoost risk-scoring
methodology hold up on real, large-scale fraud data?** It trains the *same*
estimator family used by `agents/risk_agent.py` on the 590K-row IEEE-CIS
`train_transaction` set and reports validation ROC-AUC / PR-AUC.

It is **completely standalone**: it does not import or affect the return-triage
pipeline, its data, policy corpus, or evaluation scoreboard.

### Run

```powershell
# from the repo root, with the kaggle CSVs in ../kaggle (or pass --data-dir)
python benchmarks\ieee_cis_benchmark.py                 # full 590,540 rows
python benchmarks\ieee_cis_benchmark.py --sample 150000 # faster subsample
```

Writes `benchmarks/ieee_cis_result.json` and prints the scoreboard. Expect
validation ROC-AUC in the ~0.90–0.94 range on the full set — evidence that the
risk-scoring approach generalizes from our synthetic return data to real,
imbalanced, large-scale fraud data.

## PaySim scale benchmark

Second suggested dataset: PaySim mobile-money fraud (6.36M rows, ~0.13% fraud —
extreme imbalance). Same calibrated-XGBoost methodology, with engineered
balance-error features (`errorBalanceOrig/Dest`) that are the canonical strong
PaySim signals.

```powershell
python benchmarks\paysim_benchmark.py                   # full 6,362,620 rows
python benchmarks\paysim_benchmark.py --sample 800000   # faster subsample
```

Writes `benchmarks/paysim_result.json`. Demonstrates the approach holds even at
6M+ rows and ~0.1% fraud — the imbalance regime closest to real return fraud.

### How to present it

One slide: *"Our risk-scoring methodology isn't tied to synthetic data — the same
calibrated-XGBoost approach scores real 590K-row IEEE-CIS payment fraud at
ROC-AUC ≈ 0.9x. We use purpose-built return features in the product because
return-fraud has no public dataset, but the ML backbone is proven at scale."*
