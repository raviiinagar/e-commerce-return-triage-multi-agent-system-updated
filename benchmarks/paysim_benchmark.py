"""PaySim scale benchmark — SUPPLEMENTARY, not part of the return pipeline.

Second of the brief's suggested datasets (after IEEE-CIS). Trains the *same*
calibrated-XGBoost methodology used by the return system's risk agent on the
6.36M-row PaySim mobile-money fraud log, to show the ML backbone holds on an
extremely imbalanced (~0.13% fraud) real-scale fraud dataset.

Standalone: does not import or affect the return-triage system.

Usage:
    python benchmarks/paysim_benchmark.py                 # full 6.36M rows
    python benchmarks/paysim_benchmark.py --sample 800000 # faster subsample
    python benchmarks/paysim_benchmark.py --data-dir "C:/path/to/kaggle"
"""

from __future__ import annotations

import argparse
import glob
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


def _find_csv(data_dir: Path) -> Path:
    # PaySim ships as PS_*_log.csv inside a "Synthetic Financial Datasets" folder.
    for pattern in ("Synthetic Financial Datasets/*.csv", "**/PS_*log.csv", "*.csv"):
        hits = glob.glob(str(data_dir / pattern), recursive=True)
        if hits:
            return Path(hits[0])
    raise SystemExit(f"PaySim CSV not found under {data_dir} — pass --data-dir")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(Path(__file__).resolve().parents[2] / "kaggle"))
    parser.add_argument("--sample", type=int, default=None, help="subsample N rows for speed")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent / "paysim_result.json"))
    args = parser.parse_args()

    path = _find_csv(Path(args.data_dir))
    t0 = time.perf_counter()
    df = pd.read_csv(path, nrows=args.sample)
    print(f"Loaded {len(df):,} rows from {path.name}  (fraud rate {df['isFraud'].mean():.4%})")

    # Engineered balance-error features are the canonical strong PaySim signals:
    # a genuine transaction reconciles the balances; fraud often does not.
    df["errorBalanceOrig"] = df["oldbalanceOrg"] - df["amount"] - df["newbalanceOrig"]
    df["errorBalanceDest"] = df["newbalanceDest"] - df["oldbalanceDest"] - df["amount"]

    numeric = ["step", "amount", "oldbalanceOrg", "newbalanceOrig",
               "oldbalanceDest", "newbalanceDest", "errorBalanceOrig", "errorBalanceDest"]
    categorical = ["type"]
    # Avoid materializing a second frame for millions of rows.  Drop columns we
    # do not train on in place, then reuse the compact source frame directly.
    target = df.pop("isFraud").astype(int)
    keep = set(numeric + categorical)
    df.drop(columns=[c for c in df.columns if c not in keep], inplace=True)
    features = df

    x_train, x_val, y_train, y_val = train_test_split(
        features, target, test_size=0.20, random_state=SEED, stratify=target
    )

    preprocess = ColumnTransformer(
        transformers=[
            ("numeric", "passthrough", numeric),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), categorical),
        ]
    )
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
    result = {
        "dataset": "PaySim Synthetic Financial (mobile-money fraud)",
        "rows": int(len(df)),
        "features": int(len(numeric) + len(categorical)),
        "fraud_rate": round(float(target.mean()), 5),
        "validation_roc_auc": round(float(roc_auc_score(y_val, proba)), 4),
        "validation_pr_auc": round(float(average_precision_score(y_val, proba)), 4),
        "wall_time_seconds": round(time.perf_counter() - t0, 1),
    }
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")

    print("\n=== PaySim SCALE BENCHMARK ===")
    for k, v in result.items():
        print(f"  {k}: {v}")
    print(f"\nSaved: {args.out}")
    print("Note: supplementary benchmark only — the return-triage system is unaffected.")


if __name__ == "__main__":
    main()
