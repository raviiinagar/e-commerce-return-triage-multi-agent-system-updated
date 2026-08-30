"""Calibrated XGBoost fraud-risk model and its reproducible training CLI."""

from __future__ import annotations

import argparse
import pickle
from functools import lru_cache
from pathlib import Path

import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from xgboost import XGBClassifier

from common.schemas import SharedState


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TRAINING_DATA_PATH = PROJECT_ROOT / "data" / "returns.csv"
MODEL_PATH = PROJECT_ROOT / "models" / "risk_model.pkl"
SEED = 42

NUMERIC_FEATURES = [
    "account_age_days",
    "total_orders",
    "total_returns",
    "return_to_order_ratio",
    "prior_fraud_flags",
    "order_value",
    "days_since_delivery",
    "return_window_days",
    "delivery_scan_confirmed",
    "event_adjacent",
]
CATEGORICAL_FEATURES = ["category"]
MODEL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

# Category -> return-window length (mirrors data/generate_synthetic.CATEGORIES and
# data/policies/clause_index.json). Lets the model see days_since_delivery relative
# to the window, so it can learn the "returned near the deadline" late-return pattern.
CATEGORY_WINDOW_DAYS = {
    "electronics": 7,
    "apparel": 10,
    "footwear": 10,
    "beauty": 7,
    "innerwear": 0,
    "grocery": 0,
}


def _window_for(category: object) -> int:
    return CATEGORY_WINDOW_DAYS.get(str(category).strip().lower(), 7)


def train_risk_model(
    csv_path: Path = TRAINING_DATA_PATH, model_path: Path = MODEL_PATH
) -> tuple[float, float]:
    """Fit and persist a seeded, calibrated fraud-vs-legitimate classifier.

    Trains on CLEAR cases only (Fraud vs Legitimate). Borderline is excluded so
    the model does not learn borderline == legit; borderline is scored at
    inference and lands mid-range, and is routed to Escalate by the fusion rules.
    """
    dataset = pd.read_csv(csv_path)
    dataset = dataset[dataset["true_nature"].isin(["Fraud", "Legitimate"])].copy()
    features = dataset.loc[:, MODEL_FEATURES].copy()
    features["delivery_scan_confirmed"] = features["delivery_scan_confirmed"].astype(int)
    features["event_adjacent"] = features["event_adjacent"].astype(int)
    target = (dataset["true_nature"] == "Fraud").astype(int)

    x_train, x_val, y_train, y_val = train_test_split(
        features,
        target,
        test_size=0.20,
        random_state=SEED,
        stratify=target,
    )
    preprocessing = ColumnTransformer(
        transformers=[
            ("numeric", "passthrough", NUMERIC_FEATURES),
            ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )
    base_model = XGBClassifier(
        n_estimators=250,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.9,
        colsample_bytree=0.9,
        eval_metric="logloss",
        random_state=SEED,
        n_jobs=1,
    )
    estimator = Pipeline([( "preprocess", preprocessing), ("xgboost", base_model)])
    calibrated_model = CalibratedClassifierCV(estimator=estimator, method="sigmoid", cv=3)
    calibrated_model.fit(x_train, y_train)

    train_auc = roc_auc_score(y_train, calibrated_model.predict_proba(x_train)[:, 1])
    val_auc = roc_auc_score(y_val, calibrated_model.predict_proba(x_val)[:, 1])
    model_path.parent.mkdir(parents=True, exist_ok=True)
    with model_path.open("wb") as model_file:
        pickle.dump(calibrated_model, model_file)
    _load_model.cache_clear()
    return train_auc, val_auc


@lru_cache(maxsize=1)
def _load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Risk model is missing at {MODEL_PATH}. "
            "Train it once with: python -m agents.risk_agent --train"
        )
    with MODEL_PATH.open("rb") as model_file:
        return pickle.load(model_file)


def run_risk_agent(state: SharedState) -> SharedState:
    """Score the data agent's behavioural vector with the calibrated model."""
    # The frozen Phase 1b graph fans data and risk out in parallel.  Prefer the
    # data-agent vector when supplied, but read the equivalent request facts in
    # that parallel branch without mutating state.features.
    if all(feature in state.features for feature in MODEL_FEATURES):
        feature_row = {feature: state.features[feature] for feature in MODEL_FEATURES}
    else:
        account = state.request.account
        order = state.request.order
        feature_row = {
            "account_age_days": account.account_age_days,
            "total_orders": account.total_orders,
            "total_returns": account.total_returns,
            "return_to_order_ratio": account.return_to_order_ratio,
            "prior_fraud_flags": account.prior_fraud_flags,
            "order_value": order.order_value,
            "days_since_delivery": order.days_since_delivery,
            "return_window_days": _window_for(order.category),
            "delivery_scan_confirmed": order.delivery_scan_confirmed,
            "event_adjacent": order.event_adjacent,
            "category": order.category,
        }
    # Derive the window when it isn't already supplied (e.g. data-agent vector
    # predates this feature), so the fast path and the fallback stay in lockstep.
    feature_row.setdefault("return_window_days", _window_for(feature_row.get("category")))
    row = pd.DataFrame([feature_row])
    row["delivery_scan_confirmed"] = row["delivery_scan_confirmed"].astype(int)
    row["event_adjacent"] = row["event_adjacent"].astype(int)
    probability = float(_load_model().predict_proba(row)[0, 1])
    state.risk_score = max(0.0, min(1.0, probability))
    state.run_log.append("risk_agent: scored calibrated XGBoost model")
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the calibrated return-fraud risk model")
    parser.add_argument("--train", action="store_true", help="fit and write models/risk_model.pkl")
    args = parser.parse_args()
    if not args.train:
        parser.error("pass --train to fit the model")
    train_auc, val_auc = train_risk_model()
    print(f"Train AUC: {train_auc:.4f}")
    print(f"Validation AUC: {val_auc:.4f}")
    print(f"Saved calibrated model: {MODEL_PATH}")


if __name__ == "__main__":
    main()


run = run_risk_agent
