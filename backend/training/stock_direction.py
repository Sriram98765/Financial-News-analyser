"""Train a price-only next-session UP/DOWN classifier on Yahoo Finance history.

This is intentionally separate from the news sentiment model. Scores are raw,
uncalibrated classifier probabilities and are not investment advice.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "artifacts" / "models" / "stock_direction.joblib"
REPORT_PATH = ROOT / "reports" / "evaluation" / "stock_direction.json"
LABELS = ("DOWN", "UP")
FEATURES = ("return_1d", "return_2d", "return_5d", "return_10d", "return_20d", "volatility_5d", "volatility_20d", "sma_gap_5d", "sma_gap_20d", "sma_gap_50d")


def _feature_rows(prices: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Build causal features for every session, including the latest session."""
    if "adjusted_close" not in prices:
        raise ValueError("Price history must contain adjusted_close.")
    close = pd.to_numeric(prices["adjusted_close"], errors="coerce").dropna().sort_index()
    close = close[~close.index.duplicated(keep="last")]
    if len(close) < 55:
        return pd.DataFrame()
    returns = close.pct_change()
    frame = pd.DataFrame(index=close.index)
    for period in (1, 2, 5, 10, 20):
        frame[f"return_{period}d"] = close.pct_change(period)
    frame["volatility_5d"] = returns.rolling(5, min_periods=5).std()
    frame["volatility_20d"] = returns.rolling(20, min_periods=20).std()
    for period in (5, 20, 50):
        frame[f"sma_gap_{period}d"] = close / close.rolling(period, min_periods=period).mean() - 1
    frame["ticker"] = ticker
    frame["session"] = pd.to_datetime(frame.index).date
    frame["target_date"] = pd.NaT
    target_dates = pd.Series(pd.to_datetime(close.index[1:]).date, index=pd.to_datetime(close.index[:-1]).date)
    frame["target_date"] = frame.session.map(target_dates)
    return frame.dropna(subset=list(FEATURES)).reset_index(drop=True)


def price_features(prices: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Build causal features and next-session binary labels from adjusted closes."""
    frame = _feature_rows(prices, ticker)
    close = pd.to_numeric(prices["adjusted_close"], errors="coerce").dropna().sort_index()
    close = close[~close.index.duplicated(keep="last")]
    next_direction = np.where(close.shift(-1) > close, "UP", "DOWN")
    target = pd.Series(next_direction[:-1], index=close.index[:-1])
    frame = frame[frame.session.isin(pd.to_datetime(target.index).date)].copy()
    target_by_date = dict(zip(pd.to_datetime(target.index).date, target.to_numpy()))
    frame["target"] = frame.session.map(target_by_date)
    return frame.dropna(subset=["target"]).reset_index(drop=True)


def _metrics(y_true: list[str], y_pred: list[str]) -> dict:
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=LABELS, zero_division=0
    )
    macro = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision_macro": float(macro[0]), "recall_macro": float(macro[1]), "f1_macro": float(macro[2]),
        "per_class": {label: {"precision": float(precision[i]), "recall": float(recall[i]), "f1": float(f1[i]), "support": int(support[i])} for i, label in enumerate(LABELS)},
        "confusion_matrix": {"labels": list(LABELS), "values": confusion_matrix(y_true, y_pred, labels=LABELS).tolist()},
    }


def chronological_split(data: pd.DataFrame):
    """Split by shared sessions while keeping each target inside its window."""
    sessions = sorted(data["session"].unique())
    if len(sessions) < 3:
        raise ValueError("At least three distinct sessions are required for chronological splitting.")
    train_end = sessions[int(len(sessions) * .70) - 1]
    validation_end = sessions[int(len(sessions) * .85) - 1]
    train = data[(data.session <= train_end) & (data.target_date <= train_end)]
    validation = data[
        (data.session > train_end)
        & (data.session <= validation_end)
        & (data.target_date <= validation_end)
    ]
    test = data[data.session > validation_end]
    return train, validation, test, train_end, validation_end


def train_stock_direction(price_histories: dict[str, pd.DataFrame], model_path: Path = MODEL_PATH, report_path: Path = REPORT_PATH) -> dict:
    """Train/evaluate using a strict chronological split shared by all tickers."""
    frames = [price_features(prices, ticker) for ticker, prices in price_histories.items()]
    data = pd.concat([frame for frame in frames if not frame.empty], ignore_index=True) if any(not f.empty for f in frames) else pd.DataFrame()
    if data.empty or data["session"].nunique() < 100:
        raise ValueError("At least 100 distinct sessions and usable price history are required.")
    # A label is only knowable at target_date, so boundary rows are purged.
    train, validation, test, train_end, validation_end = chronological_split(data)
    if min(len(train), len(validation), len(test)) == 0:
        raise ValueError("Chronological train, validation, and test partitions must all contain rows.")

    # Compare model families and regularization on validation only. The final
    # chronological test window is never used to select parameters.
    candidates = []
    for c in (.01, .1, 1.0, 10.0):
        candidate = LogisticRegression(C=c, class_weight="balanced", max_iter=2000, random_state=42)
        candidate.fit(train[list(FEATURES)], train.target)
        score = precision_recall_fscore_support(validation.target, candidate.predict(validation[list(FEATURES)]), average="macro", zero_division=0)[2]
        candidates.append((float(score), "Logistic Regression", c, candidate))
    forest = RandomForestClassifier(
        n_estimators=150,
        max_depth=8,
        min_samples_leaf=10,
        class_weight="balanced_subsample",
        random_state=42,
        n_jobs=-1,
    )
    forest.fit(train[list(FEATURES)], train.target)
    forest_score = precision_recall_fscore_support(
        validation.target,
        forest.predict(validation[list(FEATURES)]),
        average="macro",
        zero_division=0,
    )[2]
    candidates.append((float(forest_score), "Random Forest", None, forest))
    best_score, best_name, best_c, best_model = max(candidates, key=lambda item: item[0])

    # Refit on train + validation, preserving the untouched future test window.
    fit_data = pd.concat([train, validation])
    if best_name == "Random Forest":
        model = RandomForestClassifier(
            n_estimators=150,
            max_depth=8,
            min_samples_leaf=10,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1,
        )
    else:
        model = LogisticRegression(C=best_c, class_weight="balanced", max_iter=2000, random_state=42)
    model.fit(fit_data[list(FEATURES)], fit_data.target)
    test_pred = model.predict(test[list(FEATURES)]).tolist()
    majority = fit_data.target.value_counts().idxmax()
    baseline_pred = [majority] * len(test)
    test_metrics = _metrics(test.target.tolist(), test_pred)
    baseline_metrics = _metrics(test.target.tolist(), baseline_pred)
    report = {
        "model_name": f"Price-only {best_name}",
        "selected_model": best_name,
        "training_status": "trained",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data_source": "Yahoo Finance daily adjusted close, fetched with yfinance",
        "symbols": sorted(data.ticker.unique().tolist()),
        "feature_columns": list(FEATURES),
        "target": "Next trading session adjusted close > current session adjusted close",
        "split_protocol": "chronological_target_date_purged",
        "split_note": "Training and validation labels are excluded when the next-session target date crosses the partition boundary.",
        "classes": list(LABELS), "horizon": "next trading session",
        "rows": int(len(data)), "train_rows": int(len(train)), "validation_rows": int(len(validation)), "test_rows": int(len(test)),
        "session_counts": {"train": int(train.session.nunique()), "validation": int(validation.session.nunique()), "test": int(test.session.nunique())},
        "split_dates": {"train_through": str(train_end), "validation_through": str(validation_end), "test_from": str(min(test.session)), "test_through": str(max(test.session))},
        "selected_C": best_c, "validation_macro_f1": best_score,
        "validation_candidates": [
            {"model": name, "C": c, "macro_f1": score}
            for score, name, c, _ in candidates
        ],
        "class_distribution": {
            "all": {str(k): int(v) for k, v in data.target.value_counts().items()},
            "train": {str(k): int(v) for k, v in train.target.value_counts().items()},
            "validation": {str(k): int(v) for k, v in validation.target.value_counts().items()},
            "test": {str(k): int(v) for k, v in test.target.value_counts().items()},
        },
        "test": test_metrics,
        "majority_baseline_label": majority, "majority_baseline_test": baseline_metrics,
        "beats_majority_baseline": (
            test_metrics["accuracy"] > baseline_metrics["accuracy"]
            and test_metrics["f1_macro"] > baseline_metrics["f1_macro"]
        ),
        "model_status": "eligible_for_review" if (
            test_metrics["accuracy"] > baseline_metrics["accuracy"]
            and test_metrics["f1_macro"] > baseline_metrics["f1_macro"]
        ) else "experimental",
        "probability_note": "Raw classifier probabilities; not calibrated.",
        "limitations": "Price context only; no historical news is joined or timestamp-aligned. No Financial PhraseBank sentiment labels are used. No exchange-calendar normalization, trading costs, or slippage. Not investment advice.",
        "model_file": str(model_path.relative_to(ROOT)) if model_path.is_relative_to(ROOT) else str(model_path),
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def predict_direction(model, prices: pd.DataFrame) -> tuple[str, float]:
    """Return class and raw probability for most recent completed feature row."""
    features = _feature_rows(prices, "selected")
    if features.empty:
        raise ValueError("Not enough recent price history to calculate model features.")
    row = features.iloc[[-1]][list(FEATURES)]
    probabilities = model.predict_proba(row)[0]
    index = int(np.argmax(probabilities))
    return str(model.classes_[index]), float(probabilities[index])


if __name__ == "__main__":
    import json
    from backend.services.stocks import fetch_stock_history

    symbols = ("AAPL", "MSFT", "AMZN", "GOOGL", "JPM", "WMT", "XOM", "NVDA")
    histories = {}
    for symbol in symbols:
        try:
            histories[symbol] = fetch_stock_history(symbol, period="5y")
            print(f"Loaded {symbol}: {len(histories[symbol])} sessions")
        except Exception as exc:
            print(f"Skipped {symbol}: {type(exc).__name__}: {exc}")
    print(json.dumps(train_stock_direction(histories), indent=2))
