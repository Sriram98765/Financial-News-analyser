import os
import asyncio
import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from backend.services.stock_providers.alpaca_provider import AlpacaProvider, _alpaca_error
from backend.services.stock_providers.base import StockProviderError, UnsupportedMarketOperation
from backend.services.stock_providers.nse_provider import NSEProvider
from backend.services.stock_providers.stock_router import get_history, resolve_market


class StockProviderTests(unittest.TestCase):
    def test_missing_alpaca_credentials_is_clear(self):
        with patch.dict(os.environ, {"ALPACA_API_KEY": "", "ALPACA_SECRET_KEY": ""}):
            with self.assertRaisesRegex(StockProviderError, "credentials"):
                AlpacaProvider().get_history("AAPL", date(2026, 1, 1), date(2026, 1, 2))

    def test_alpaca_history_uses_iex_and_iterates_pages(self):
        frame = pd.DataFrame(
            [{"open": 10, "high": 12, "low": 9, "close": 11, "volume": 100}],
            index=pd.DatetimeIndex(["2026-01-02T15:00:00Z"], name="timestamp"),
        )
        second = frame.copy()
        second.index = pd.DatetimeIndex(["2026-01-03T15:00:00Z"], name="timestamp")
        client = SimpleNamespace(get_stock_bars=lambda request: iter([SimpleNamespace(df=frame), SimpleNamespace(df=second)]))
        provider = AlpacaProvider(client=client)
        result = provider.get_history("AAPL", date(2026, 1, 1), date(2026, 1, 3))
        self.assertEqual(result["source"], "Alpaca IEX")
        self.assertEqual(result["market"], "US")
        self.assertEqual(result["currency"], "USD")
        self.assertTrue(result["is_delayed"])
        self.assertEqual(len(result["bars"]), 2)
        self.assertEqual(result["bars"][0]["close"], 11.0)
        self.assertIn("IEX venue only", result["feed_coverage"])

    def test_invalid_alpaca_interval_is_rejected(self):
        with self.assertRaisesRegex(StockProviderError, "Unsupported interval"):
            AlpacaProvider._timeframe("2Min")

    def test_alpaca_rate_limit_is_reported(self):
        error = _alpaca_error(SimpleNamespace(status_code=429))
        self.assertIn("rate limit", str(error).casefold())

    def test_market_resolution_requires_metadata_for_unknown_suffix(self):
        with self.assertRaisesRegex(StockProviderError, "ambiguous"):
            resolve_market("ACME.NS")
        self.assertEqual(resolve_market("RELIANCE.NS")["market"], "IN")
        self.assertEqual(resolve_market("AAPL")["market"], "US")

    def test_nse_naive_timestamps_are_interpreted_as_india_time(self):
        bar = NSEProvider._normalize_nse_bar({
            "timestamp": "2026-01-02T09:15:00", "open": 100, "high": 102,
            "low": 99, "close": 101, "volume": 1234,
        })
        self.assertEqual(bar["timestamp"], "2026-01-02T03:45:00Z")
        self.assertEqual(bar["close"], 101)

    def test_nse_daily_history_is_tagged_and_normalized(self):
        provider = NSEProvider()
        tool = {"name": "stock_history", "inputSchema": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]}}
        with patch.object(provider, "_select", return_value=tool), patch.object(
            provider, "_execute", return_value={"history": [{"date": "2026-01-02", "OPEN": 100, "HIGH": 102, "LOW": 99, "CLOSE": 101, "VOLUME": 500}]}
        ):
            result = provider.get_history("RELIANCE", date(2026, 1, 2), date(2026, 1, 2))
        self.assertEqual(result["source"], "NSE Bhavcopy MCP")
        self.assertEqual(result["currency"], "INR")
        self.assertEqual(result["exchange"], "NSE")
        self.assertEqual(result["bars"][0]["close"], 101.0)

    def test_nse_quote_fields_are_normalized(self):
        provider = NSEProvider()
        tool = {"name": "cm_get_stock_quote", "inputSchema": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]}}
        payload = {"updatedAt": "2026-12-10T07:00:00Z", "stock": {
            "symbol": "RELIANCE", "lastTradedPrice": 1300.5, "openPrice": 1310,
            "highPrice": 1320, "lowPrice": 1290, "preClosePrice": 1315,
            "change": -14.5, "perChange": -1.1, "volume": 10000,
        }}
        with patch.object(provider, "_select", return_value=tool), patch.object(provider, "_execute", return_value=payload):
            result = provider.get_quote("RELIANCE")
        self.assertEqual(result["quote"]["last_price"], 1300.5)
        self.assertEqual(result["currency"], "INR")
        self.assertTrue(result["is_delayed"])
        self.assertEqual(result["timestamp"], payload["updatedAt"])

    def test_nse_unsupported_intraday_is_explicit(self):
        provider = NSEProvider()
        with patch.object(provider, "_select", return_value=None):
            with self.assertRaisesRegex(UnsupportedMarketOperation, "does not expose intraday"):
                provider.get_intraday("RELIANCE")

    def test_nse_mcp_connection_failure_is_reported(self):
        provider = NSEProvider()
        with patch("mcp.Client", side_effect=OSError("offline")):
            with self.assertRaisesRegex(StockProviderError, "NSE MCP connection failed"):
                asyncio.run(provider._discover("https://mcp.example.test/mcp"))

    def test_nse_history_schema_arguments_are_adapted_and_paginated(self):
        provider = NSEProvider()
        tool = {"name": "get_stock_history", "inputSchema": {
            "type": "object", "properties": {"symbol": {"type": "string"}, "months": {"type": "integer"}, "endDate": {"type": "string"}},
            "required": ["symbol", "months", "endDate"],
        }}
        args = provider._arguments(tool, symbol="RELIANCE", start=date(2026, 1, 1), end=date(2026, 3, 31))
        self.assertEqual(args, {"symbol": "RELIANCE", "months": 3, "endDate": "2026-03-31"})
        first = {"history": [{"date": "2026-03-30", "OPEN": 1, "HIGH": 2, "LOW": 1, "CLOSE": 2, "VOLUME": 10}], "next_end_date": "2025-12-31"}
        second = {"history": [{"date": "2025-12-30", "OPEN": 1, "HIGH": 2, "LOW": 1, "CLOSE": 2, "VOLUME": 11}]}
        with patch.object(provider, "_select", return_value=tool), patch.object(provider, "_execute", side_effect=[first, second]) as execute:
            result = provider.get_history("RELIANCE", date(2025, 12, 1), date(2026, 3, 31))
        self.assertEqual(len(result["bars"]), 2)
        self.assertEqual(execute.call_count, 2)


if __name__ == "__main__":
    unittest.main()
