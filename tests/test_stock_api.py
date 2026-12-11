import unittest
import os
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
        fetch_history.assert_called_once_with("AAPL", "3mo", None, None, None, None)

    def test_direction_endpoint_is_removed(self):
        response = self.client.post("/api/stocks/direction", json={"query": "AAPL"})
        self.assertEqual(response.status_code, 404)

    def test_invalid_intraday_interval_is_rejected(self):
        response = self.client.post("/api/stocks/intraday", json={"ticker": "AAPL", "market": "US", "interval": "2Min"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Intraday interval", response.json()["detail"])

    def test_history_requires_alpaca_credentials_for_us_market(self):
        with patch.dict(os.environ, {"ALPACA_API_KEY": "", "ALPACA_SECRET_KEY": ""}):
            response = self.client.post("/api/stocks/history", json={"ticker": "AAPL", "market": "US"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("Alpaca credentials", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
