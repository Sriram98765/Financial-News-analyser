import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import joblib

from backend.training.stock_direction import (
    MODEL_PATH,
    predict_direction,
    price_features,
    chronological_split,
    train_stock_direction,
)


class StockDirectionTests(unittest.TestCase):
    def make_prices(self, seed=11):
        rng = np.random.default_rng(seed)
        returns = rng.normal(0.0005, 0.02, 400)
        close = 100 * np.cumprod(1 + returns)
        return pd.DataFrame(
            {"adjusted_close": close},
            index=pd.bdate_range("2023-01-02", periods=len(close), tz="UTC"),
        )

    def test_target_date_is_the_next_available_trading_session(self):
        prices = self.make_prices()
        rows = price_features(prices, "TEST")
        last = rows.iloc[-1]
        self.assertEqual(last["target_date"], prices.index[-1].date())
        self.assertEqual(last["session"], prices.index[-2].date())

    def test_chronological_windows_never_train_on_future_targets(self):
        rows = price_features(self.make_prices(), "TEST")
        train, validation, test, train_end, validation_end = chronological_split(rows)
        self.assertLessEqual(max(train.target_date), train_end)
        self.assertLessEqual(max(validation.target_date), validation_end)
        self.assertGreater(min(validation.session), train_end)
        self.assertGreater(min(test.session), validation_end)

    def test_training_uses_validation_selection_and_target_date_purging(self):
        histories = {"TEST": self.make_prices()}
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            report = train_stock_direction(
                histories,
                model_path=root / "direction.joblib",
                report_path=root / "direction.json",
            )
            self.assertEqual(report["split_protocol"], "chronological_target_date_purged")
            self.assertTrue(report["validation_candidates"])
            self.assertEqual(
                {item["model"] for item in report["validation_candidates"]},
                {"Logistic Regression", "Random Forest"},
            )
            self.assertLessEqual(
                report["split_dates"]["train_through"],
                report["split_dates"]["validation_through"],
            )
            self.assertTrue((root / "direction.joblib").is_file())

    def test_predict_direction_requires_sufficient_price_history(self):
        from sklearn.linear_model import LogisticRegression

        model = LogisticRegression().fit([[0] * 10, [1] * 10], ["DOWN", "UP"])
        with self.assertRaisesRegex(ValueError, "Not enough recent"):
            predict_direction(model, self.make_prices().iloc[:40])

    def test_saved_direction_artifact_loads_and_accepts_current_feature_format(self):
        model = joblib.load(MODEL_PATH)
        label, score = predict_direction(model, self.make_prices())
        self.assertIn(label, {"UP", "DOWN"})
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)


if __name__ == "__main__":
    unittest.main()
