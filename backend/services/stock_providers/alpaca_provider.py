import os
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from backend.services.stock_providers.base import StockProviderError, UnsupportedMarketOperation
from backend.services.stock_providers.cache import stock_cache
from backend.services.stock_providers.normalizer import INTERVALS, normalize_bar, normalize_response


class AlpacaProvider:
    def __init__(self, client=None, trading_client=None):
        self._client = client
        self._trading_client = trading_client

    def _clients(self):
        if self._client is not None:
            return self._client
        key, secret = os.getenv("ALPACA_API_KEY", "").strip(), os.getenv("ALPACA_SECRET_KEY", "").strip()
        if not key or not secret:
            raise StockProviderError("Alpaca credentials are required. Configure ALPACA_API_KEY and ALPACA_SECRET_KEY.")
        try:
            from alpaca.data.historical import StockHistoricalDataClient
            from alpaca.trading.client import TradingClient
            data_url = os.getenv("ALPACA_DATA_URL", "https://data.alpaca.markets").strip() or "https://data.alpaca.markets"
            self._client = StockHistoricalDataClient(key, secret, url_override=data_url)
            self._trading_client = TradingClient(key, secret, paper=True)
        except ImportError as exc:
            raise StockProviderError("Install alpaca-py to enable US market data.") from exc
        return self._client

    @staticmethod
    def _timeframe(interval):
        if interval not in INTERVALS:
            raise StockProviderError(f"Unsupported interval {interval}. Choose {', '.join(INTERVALS)}.")
        from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
        unit_name, amount = INTERVALS[interval]
        unit = getattr(TimeFrameUnit, unit_name)
        return TimeFrame(amount, unit)

    @staticmethod
    def _datetime(value, end=False):
        if value is None:
            return datetime.now(timezone.utc) if end else datetime.now(timezone.utc) - timedelta(days=365)
        if isinstance(value, datetime):
            return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
        if isinstance(value, date):
            return datetime.combine(value + (timedelta(days=1) if end else timedelta()), time.min, timezone.utc)
        raise StockProviderError("Invalid time range supplied.")

    def _bars(self, symbol, start, end, interval):
        client = self._clients()
        try:
            from alpaca.common.enums import Sort
            from alpaca.data.enums import DataFeed
            from alpaca.data.requests import StockBarsRequest
            request = StockBarsRequest(symbol_or_symbols=symbol, start=self._datetime(start), end=self._datetime(end, True),
                                       timeframe=self._timeframe(interval), feed=DataFeed(os.getenv("ALPACA_DATA_FEED", "iex").lower()),
                                       sort=Sort.ASC, limit=10000)
            # alpaca-py 0.45+ paginates inside get_stock_bars and returns a BarSet;
            # older client adapters used here may still return an iterable of pages.
            response = client.get_stock_bars(request)
            pages = [response] if hasattr(response, "df") else response
            out = []
            for page in pages:
                frame = page.df
                if frame is None or frame.empty:
                    continue
                if hasattr(frame.index, "names") and "symbol" in frame.index.names:
                    try:
                        frame = frame.xs(symbol, level="symbol")
                    except KeyError:
                        continue
                for timestamp, row in frame.iterrows():
                    out.append(normalize_bar({"timestamp": timestamp, **row.to_dict()}))
            return out
        except StockProviderError:
            raise
        except Exception as exc:
            raise _alpaca_error(exc) from exc

    def get_history(self, symbol: str, start=None, end=None, interval="1Day") -> dict[str, Any]:
        if interval != "1Day":
            raise StockProviderError("Historical daily requests require interval 1Day; use intraday for smaller intervals.")
        return self._get(symbol, start, end, interval, "historical", 3600)

    def get_intraday(self, symbol: str, start=None, end=None, interval="1Min") -> dict[str, Any]:
        if interval not in ("1Min", "5Min", "15Min", "1Hour"):
            raise StockProviderError("Intraday interval must be 1Min, 5Min, 15Min or 1Hour.")
        return self._get(symbol, start, end, interval, "intraday", 60)

    def _get(self, symbol, start, end, interval, data_type, ttl):
        feed = os.getenv("ALPACA_DATA_FEED", "iex").strip().lower()
        key = f"alpaca:{symbol}:{start}:{end}:{interval}:{feed}"
        cached = stock_cache.get(key)
        if cached is not None:
            return cached
        bars = self._bars(symbol, start, end, interval)
        result = normalize_response(symbol=symbol, company=None, exchange="US equities (IEX)" if feed == "iex" else "US equities",
                                   market="US", currency="USD", interval=interval,
                                   source=f"Alpaca {feed.upper()}", data_type=data_type,
                                   is_delayed=data_type != "quote" and feed == "iex", bars=bars)
        result["delay_status"] = "Historical bars may exclude the latest 15 minutes on Basic." if feed == "iex" else "Check Alpaca plan and feed entitlements."
        result["feed_coverage"] = "IEX venue only; not consolidated US SIP data." if feed == "iex" else feed.upper()
        stock_cache.set(key, result, ttl)
        return result

    def get_quote(self, symbol: str) -> dict[str, Any]:
        cache_key = f"alpaca:quote:{symbol}:{os.getenv('ALPACA_DATA_FEED', 'iex')}"
        cached = stock_cache.get(cache_key)
        if cached is not None:
            return cached
        client = self._clients()
        try:
            from alpaca.data.enums import DataFeed
            from alpaca.data.requests import StockLatestQuoteRequest, StockLatestTradeRequest
            feed = DataFeed(os.getenv("ALPACA_DATA_FEED", "iex").lower())
            quote = client.get_stock_latest_quote(StockLatestQuoteRequest(symbol_or_symbols=symbol, feed=feed))[symbol]
            trade = client.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=symbol, feed=feed))[symbol]
            quote_data = {"bid_price": float(quote.bid_price), "ask_price": float(quote.ask_price),
                          "bid_size": int(quote.bid_size), "ask_size": int(quote.ask_size),
                          "trade_price": float(trade.price), "trade_size": int(trade.size),
                          "trade_timestamp": trade.timestamp.isoformat()}
            result = normalize_response(symbol=symbol, company=None, exchange="US equities (IEX)", market="US", currency="USD",
                                        interval="quote", source="Alpaca IEX", data_type="quote", is_delayed=True, bars=[], quote=quote_data)
            result["is_delayed"] = False
            result["delay_status"] = "IEX venue quote/trade; exchange-limited, not consolidated US SIP."
            result["feed_coverage"] = "IEX venue only; not consolidated US SIP data."
            stock_cache.set(cache_key, result, 15)
            return result
        except Exception as exc:
            raise _alpaca_error(exc) from exc

    
    def search_symbol(self, query: str) -> list[dict[str, Any]]:
        self._clients()

        key = f"alpaca:search:{query.strip().casefold()}"
        cached = stock_cache.get(key)

        if cached is not None:
            return cached

        try:
            from alpaca.trading.enums import AssetClass
            from alpaca.trading.requests import GetAssetsRequest

            search_params = GetAssetsRequest(
                asset_class=AssetClass.US_EQUITY
            )

            assets = self._trading_client.get_all_assets(search_params)

            q = query.strip().casefold()

            results = [
                {
                    "symbol": asset.symbol,
                    "company": asset.name,
                    "exchange": str(asset.exchange),
                    "market": "US",
                    "currency": "USD",
                }
                for asset in assets
                if q in (asset.symbol or "").casefold()
                or q in (asset.name or "").casefold()
            ][:10]

            stock_cache.set(key, results, 300)
            return results

        except Exception as exc:
            raise _alpaca_error(exc) from exc


def _alpaca_error(exc):
    text = str(exc).casefold()
    status = getattr(exc, "status_code", None)
    if status == 401 or "unauthorized" in text or "authentication" in text:
        return StockProviderError("Alpaca authentication failed; check the configured API credentials.")
    if status == 429 or "rate limit" in text or "too many requests" in text:
        return StockProviderError("Alpaca rate limit reached. Retry after a short pause.")
    if status in (400, 404) or "symbol" in text and ("invalid" in text or "not found" in text):
        return StockProviderError("Alpaca rejected the symbol or requested market data.")
    if isinstance(exc, ImportError):
        return StockProviderError("Install alpaca-py to enable US market data.")
    return StockProviderError(f"Alpaca market data request failed ({type(exc).__name__}).")

