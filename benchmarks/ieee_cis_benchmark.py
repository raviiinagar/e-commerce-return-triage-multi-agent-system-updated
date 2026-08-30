"""IEEE-CIS scale benchmark — SUPPLEMENTARY, not part of the return pipeline.

Purpose: show that the *same* XGBoost risk-scoring methodology used by the return
system (`agents/risk_agent.py`) generalizes to a real, large-scale fraud dataset —
the 590K-row IEEE-CIS Fraud Detection set suggested in the GRiD 8.0 brief.

This does NOT touch the return-triage system, its data, policy, or evaluation. It
is a standalone credit-card-fraud benchmark that answers "does the ML approach hold
up on real, big data?" (payment fraud here; the return system uses purpose-built
return features because no public return-fraud dataset exists).

Usage:
    python benchmarks/ieee_cis_benchmark.py                 # full 590K rows
    python benchmarks/ieee_cis_benchmark.py --sample 150000 # faster subsample
    python benchmarks/ieee_cis_benchmark.py --data-dir "C:/path/to/kaggle"
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBClassifier

SEED = 42
# Low-cardinality categoricals we one-hot (mirrors risk_agent's OneHotEncoder use).
# High-cardinality free-text-ish columns (email domains) are dropped for a clean,
# reproducible benchmark.
CATEGORICAL = ["ProductCD", "card4", "card6", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9"]
DROP = ["TransactionID", "TransactionDT", "isFraud", "P_emaildomain", "R_emaildomain"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(Path(__file__).resolve().parents[2] / "kaggle"))
    parser.add_argument("--sample", type=int, default=None, help="subsample N rows for speed")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent / "ieee_cis_result.json"))
    args = parser.parse_args()

    path = Path(args.data_dir) / "train_transaction.csv"
    if not path.exists():
        raise SystemExit(f"train_transaction.csv not found in {args.data_dir} — pass --data-dir")

    t0 = time.perf_counter()
    df = pd.read_csv(path, nrows=args.sample)
    print(f"Loaded {len(df):,} rows x {df.shape[1]} cols  (fraud rate {df['isFraud'].mean():.3%})")

    # Keep the source frame as the feature frame.  Selecting hundreds of columns
    # and then calling ``copy`` makes pandas consolidate the float blocks into a
    # second 1.65 GiB array on the full IEEE-CIS data set.  The transformer below
    # selects columns by name, so feature-column order is not significant.
    target = df.pop("isFraud").astype(int)
    categorical = [c for c in CATEGORICAL if c in df.columns]
    excluded = [c for c in DROP if c in df.columns]
    df.drop(columns=excluded, inplace=True)
    numeric = [c for c in df.columns if c not in categorical]
    features = df

    x_train, x_val, y_train, y_val = train_test_split(
        features, target, test_size=0.20, random_state=SEED, stratify=target
    )

    preprocess = ColumnTransformer(
        transformers=[
            ("numeric", "passthrough", numeric),
            ("categorical", OneHotEncoder(handle_unknown="ignore", max_categories=20), categorical),
        ]
    )
    # Same estimator family as the return risk model; scale_pos_weight handles the
    # ~2% fraud imbalance that a real fraud dataset exhibits.
    pos_weight = float((y_train == 0).sum() / max(1, (y_train == 1).sum()))
    model = Pipeline([
        ("preprocess", preprocess),
        ("xgboost", XGBClassifier(
            n_estimators=400, max_depth=8, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, tree_method="hist",
            scale_pos_weight=pos_weight, eval_metric="auc",
            random_state=SEED, n_jobs=-1,
        )),
    ])

    print("Training XGBoost (same methodology as the return risk model)...")
    model.fit(x_train, y_train)
    proba = model.predict_proba(x_val)[:, 1]
    auc = roc_auc_score(y_val, proba)
    pr_auc = average_precision_score(y_val, proba)
    elapsed = time.perf_counter() - t0

    result = {
        "dataset": "IEEE-CIS Fraud Detection (train_transaction)",
        "rows": int(len(df)),
        "features": int(len(numeric) + len(categorical)),
        "fraud_rate": round(float(target.mean()), 4),
        "validation_roc_auc": round(float(auc), 4),
        "validation_pr_auc": round(float(pr_auc), 4),
        "wall_time_seconds": round(elapsed, 1),
    }
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")

    print("\n=== IEEE-CIS SCALE BENCHMARK ===")
    for k, v in result.items():
        print(f"  {k}: {v}")
    print(f"\nSaved: {args.out}")
    print("Note: supplementary benchmark only — the return-triage system is unaffected.")


if __name__ == "__main__":
    main()
