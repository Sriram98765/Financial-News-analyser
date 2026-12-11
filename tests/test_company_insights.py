import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app
from backend.services.stock_providers.base import StockProviderError, UnsupportedMarketOperation


class CompanyInsightsApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    @patch("backend.api.routes.news.fetch_company_news", return_value=([], [], []))
    @patch("backend.api.routes.news.get_quote", return_value={"quote": {"last_price": 100}, "source": "test quote", "market": "US", "exchange": "NASDAQ", "currency": "USD", "timestamp": "2026-12-10T00:00:00Z", "is_delayed": True, "delay_status": "Delayed", "feed_coverage": "IEX"})
    @patch("backend.api.routes.news.get_intraday", return_value={"bars": [{"timestamp": "2026-12-10T10:00:00Z", "close": 100}], "market": "US", "exchange": "NASDAQ", "currency": "USD", "source": "test bars", "is_delayed": True, "timestamp": "2026-12-10T10:00:00Z", "interval": "5Min", "delay_status": "Delayed", "feed_coverage": "IEX"})
    def test_intraday_chart_and_quote_metadata_are_returned(self, intraday, quote, news):
        response = self.client.post("/api/company/insights", json={"company": "Apple", "chart_mode": "intraday", "interval": "5Min"})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["chart_mode"], "intraday")
        self.assertEqual(body["prices"][0]["close"], 100)
        self.assertEqual(body["stock_metadata"]["feed_coverage"], "IEX")
        self.assertEqual(body["quote"]["source"], "test quote")
        news.assert_called_once()

    @patch("backend.api.routes.news.fetch_company_news", return_value=([], [], []))
    @patch("backend.api.routes.news.get_quote", side_effect=StockProviderError("quote unavailable"))
    @patch("backend.api.routes.news.get_intraday", side_effect=UnsupportedMarketOperation("NSE intraday unavailable"))
    def test_unsupported_intraday_keeps_company_news_response(self, intraday, quote, news):
        response = self.client.post("/api/company/insights", json={"company": "Reliance Industries", "chart_mode": "intraday"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any("Intraday data unavailable" in item for item in response.json()["warnings"]))
        news.assert_called_once()


if __name__ == "__main__":
    unittest.main()
