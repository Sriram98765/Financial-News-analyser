import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import pandas as pd

from backend.models.article import Article
from backend.services.stocks import (
    StockDataError,
    aggregate_daily_sentiment,
    fetch_stock_history,
    find_company_ticker_candidates,
    match_articles_to_company,
    compare_sentiment_to_returns,
)


class StockServiceTests(unittest.TestCase):
    @patch("backend.services.stocks.search_symbol")
    def test_ticker_search_returns_market_candidates(self, search):
        search.return_value = {"candidates": [{"market": "US", "symbol": "MSFT", "company": "Microsoft Corporation", "exchange": "NASDAQ", "currency": "USD"}], "provider_errors": []}
        candidates = find_company_ticker_candidates("Microsoft Corporation")
        self.assertEqual(candidates, [{"symbol": "MSFT", "name": "Microsoft Corporation", "exchange": "NASDAQ", "market": "US", "currency": "USD"}])

    @patch("backend.services.stock_providers.stock_router.get_history")
    def test_computes_daily_change_from_normalized_provider_bars(self, get_history):
        get_history.return_value = {"symbol": "AAPL", "market": "US", "exchange": "NASDAQ", "currency": "USD", "source": "Alpaca IEX", "is_delayed": True, "timestamp": "2026-01-03T00:00:00Z", "interval": "1Day", "bars": [
            {"timestamp": "2026-01-01T00:00:00Z", "open": 98, "high": 102, "low": 97, "close": 100.0, "volume": 10},
            {"timestamp": "2026-01-02T00:00:00Z", "open": 100, "high": 111, "low": 99, "close": 110.0, "volume": 20},
        ]}
        history = fetch_stock_history("AAPL", "1mo")
        self.assertEqual(list(history.columns), ["open", "high", "low", "close", "volume", "daily_change", "adjusted_close", "daily_change_pct"])
        self.assertEqual(history.iloc[1]["daily_change"], 10.0)
        self.assertAlmostEqual(history.iloc[1]["daily_change_pct"], 10.0)
        get_history.assert_called_once()

    @patch("backend.services.stock_providers.stock_router.get_history")
    def test_preserves_normalized_ohlcv(self, get_history):
        get_history.return_value = {"symbol": "AAPL", "market": "US", "exchange": "NASDAQ", "currency": "USD", "source": "Alpaca IEX", "is_delayed": True, "timestamp": "2026-01-03T00:00:00Z", "interval": "1Day", "bars": [
            {"timestamp": "2026-01-01T00:00:00Z", "open": 10, "high": 12, "low": 9, "close": 11, "volume": 1000},
            {"timestamp": "2026-01-02T00:00:00Z", "open": 11, "high": 13, "low": 10, "close": 12, "volume": 1200},
        ]}
        prices = fetch_stock_history("AAPL", "1mo")
        self.assertEqual(list(prices.columns), ["open", "high", "low", "close", "volume", "daily_change", "adjusted_close", "daily_change_pct"])
        self.assertEqual(prices.iloc[-1]["open"], 11)
        self.assertEqual(prices.iloc[-1]["close"], 12)
        self.assertEqual(prices.iloc[-1]["adjusted_close"], 12)
        self.assertEqual(prices.iloc[-1]["daily_change"], 1)
        self.assertEqual(prices.iloc[-1]["volume"], 1200)
        self.assertAlmostEqual(prices.iloc[-1]["daily_change_pct"], 100 / 11)

    def test_rejects_ambiguous_market_before_provider_request(self):
        with self.assertRaisesRegex(StockDataError, "Market is ambiguous"):
            fetch_stock_history("bad ticker")

    @patch("backend.services.stock_providers.stock_router.get_history")
    def test_reports_empty_market_response(self, get_history):
        get_history.return_value = {"symbol": "AAPL", "market": "US", "exchange": "NASDAQ", "currency": "USD", "source": "Alpaca IEX", "is_delayed": True, "timestamp": "2026-01-03T00:00:00Z", "interval": "1Day", "bars": []}
        with self.assertRaisesRegex(StockDataError, "No historical prices"):
            fetch_stock_history("AAPL")

    def test_matches_only_explicit_company_or_exact_text_terms(self):
        articles = [
            Article(title="AAPL shares rose after earnings."),
            Article(title="AAPLISH results are still pending."),
            Article(title="Positive results", company="Acme Inc."),
        ]

        matches = match_articles_to_company(articles, "AAPL", "Acme Inc.")

        self.assertEqual(
            [article.title for article in matches],
            ["AAPL shares rose after earnings.", "Positive results"],
        )

    def test_aggregates_daily_sentiment_without_inventing_dates(self):
        articles = [
            Article(
                title="First",
                published_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ),
            Article(
                title="Second",
                published_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            ),
            Article(title="Undated"),
        ]

        daily = aggregate_daily_sentiment(
            articles,
            ["positive", "negative", "neutral"],
        )

        self.assertEqual(
            daily,
            [
                {
                    "date": datetime(2026, 1, 1).date(),
                    "average_sentiment": 0.0,
                    "article_count": 2,
                }
            ],
        )

    def test_sentiment_return_comparison_reports_sample_and_correlation(self):
        dates = pd.date_range("2026-01-01", periods=5, tz="UTC")
        prices = pd.DataFrame({"close": [100, 101, 99, 102, 103]}, index=dates)
        daily = [
            {"date": dates[i].date(), "average_sentiment": score, "article_count": 1}
            for i, score in enumerate([0, 1, -1, 1, 1])
        ]
        result = compare_sentiment_to_returns(daily, prices)
        self.assertEqual(result["sample_size"], 4)
        self.assertIsNotNone(result["correlation"])
        self.assertEqual(result["date_range"]["start"], dates[1].date())
        self.assertIsNotNone(result["lagged_correlation"])

    def test_sentiment_return_comparison_handles_insufficient_data(self):
        prices = pd.DataFrame({"close": [100, 101]}, index=pd.date_range("2026-01-01", periods=2, tz="UTC"))
        result = compare_sentiment_to_returns([], prices)
        self.assertIsNone(result["correlation"])
        self.assertEqual(result["sample_size"], 0)


if __name__ == "__main__":
    unittest.main()
