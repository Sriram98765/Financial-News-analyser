import unittest
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

from backend.main import app


class StockApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("backend.api.routes.stocks.fetch_stock_history")
    def test_history_accepts_selected_period(self, fetch_history):
        fetch_history.return_value = pd.DataFrame(
            {"close": [100.0], "daily_change": [None], "adjusted_close": [100.0]},
            index=pd.DatetimeIndex(["2026-01-02"], name="date"),
        )

        response = self.client.post(
            "/api/stocks/history",
            json={"ticker": "AAPL", "period": "3mo"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["latest"]["close"], 100.0)
        fetch_history.assert_called_once_with("AAPL", "3mo", None, None)

    @patch("backend.api.routes.stocks.predict_direction", return_value=("UP", 0.6))
    @patch("backend.api.routes.stocks.joblib.load")
    @patch("backend.api.routes.stocks.fetch_stock_history")
    def test_direction_accepts_query_contract(self, fetch_history, load_model, predict):
        fetch_history.return_value = pd.DataFrame()
        load_model.return_value = object()

        response = self.client.post("/api/stocks/direction", json={"query": "AAPL"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["ticker"], "AAPL")
        fetch_history.assert_called_once_with("AAPL", "1y")
        predict.assert_called_once()


if __name__ == "__main__":
    unittest.main()
