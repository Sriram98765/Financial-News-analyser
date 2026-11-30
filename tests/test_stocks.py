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
)


class StockServiceTests(unittest.TestCase):
    @patch("backend.services.stocks.yf.Search")
    def test_ticker_search_returns_only_reviewable_equity_candidates(self, search_factory):
        search_factory.return_value.quotes = [
            {"quoteType": "EQUITY", "symbol": "MSFT", "longname": "Microsoft Corporation", "exchDisp": "NASDAQ"},
            {"quoteType": "ETF", "symbol": "QQQ", "longname": "Invesco QQQ Trust"},
            {"quoteType": "EQUITY", "symbol": "bad symbol", "longname": "Invalid"},
        ]

        candidates = find_company_ticker_candidates("Microsoft Corporation")

        self.assertEqual(candidates, [{"symbol": "MSFT", "name": "Microsoft Corporation", "exchange": "NASDAQ"}])

    @patch("backend.services.stocks.yf.Ticker")
    def test_computes_daily_change_from_returned_closes(self, ticker_factory):
        dates = pd.date_range("2026-01-01", periods=2, tz="UTC")
        ticker_factory.return_value.history.return_value = pd.DataFrame(
            {"Close": [100.0, 110.0]},
            index=dates,
        )

        history = fetch_stock_history("acme", "1mo")

        self.assertEqual(list(history.columns), ["close", "daily_change", "adjusted_close", "daily_change_pct"])
        self.assertEqual(history.iloc[1]["daily_change"], 10.0)
        self.assertAlmostEqual(history.iloc[1]["daily_change_pct"], 10.0)
        ticker_factory.assert_called_once_with("ACME")
        ticker_factory.return_value.history.assert_called_once_with(
            period="1mo",
            interval="1d",
            auto_adjust=False,
        )

    @patch("backend.services.stocks.yf.Ticker")
    def test_preserves_ohlc_and_adjusted_close(self, ticker_factory):
        dates = pd.date_range("2026-01-01", periods=2, tz="UTC")
        ticker_factory.return_value.history.return_value = pd.DataFrame(
            {
                "Open": [10, 11], "High": [12, 13], "Low": [9, 10],
                "Close": [11, 12], "Adj Close": [10.5, 11.5], "Volume": [1000, 1200],
            },
            index=dates,
        )
        prices = fetch_stock_history("ACME", "1mo")
        self.assertEqual(list(prices.columns), ["open", "high", "low", "close", "daily_change", "adjusted_close", "daily_change_pct", "volume"])
        self.assertEqual(prices.iloc[-1]["open"], 11)
        self.assertEqual(prices.iloc[-1]["close"], 12)
        self.assertEqual(prices.iloc[-1]["adjusted_close"], 11.5)
        self.assertEqual(prices.iloc[-1]["daily_change"], 1)
        self.assertEqual(prices.iloc[-1]["volume"], 1200)
        self.assertAlmostEqual(prices.iloc[-1]["daily_change_pct"], 100 / 11)

    @patch("backend.services.stocks.yf.Ticker")
    def test_rejects_invalid_ticker_before_network_request(self, ticker_factory):
        with self.assertRaisesRegex(StockDataError, "valid ticker"):
            fetch_stock_history("bad ticker")
        ticker_factory.assert_not_called()

    @patch("backend.services.stocks.yf.Ticker")
    def test_reports_empty_market_response(self, ticker_factory):
        ticker_factory.return_value.history.return_value = pd.DataFrame()

        with self.assertRaisesRegex(StockDataError, "No historical prices"):
            fetch_stock_history("ACME")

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


if __name__ == "__main__":
    unittest.main()
