import re
from datetime import date, datetime, timedelta, timezone

from backend.services.stock_providers.alpaca_provider import AlpacaProvider
from backend.services.stock_providers.base import StockProviderError
from backend.services.stock_providers.nse_provider import NSEProvider

US_IDENTITIES = {
    "aapl": {"symbol": "AAPL", "company": "Apple Inc.", "market": "US", "exchange": "NASDAQ"},
    "apple": {"symbol": "AAPL", "company": "Apple Inc.", "market": "US", "exchange": "NASDAQ"},
    "msft": {"symbol": "MSFT", "company": "Microsoft Corporation", "market": "US", "exchange": "NASDAQ"},
    "microsoft": {"symbol": "MSFT", "company": "Microsoft Corporation", "market": "US", "exchange": "NASDAQ"},
    "tsla": {"symbol": "TSLA", "company": "Tesla, Inc.", "market": "US", "exchange": "NASDAQ"},
    "tesla": {"symbol": "TSLA", "company": "Tesla, Inc.", "market": "US", "exchange": "NASDAQ"},
    "nvda": {"symbol": "NVDA", "company": "NVIDIA Corporation", "market": "US", "exchange": "NASDAQ"},
    "nvidia": {"symbol": "NVDA", "company": "NVIDIA Corporation", "market": "US", "exchange": "NASDAQ"},
}
IN_IDENTITIES = {
    "reliance": {"symbol": "RELIANCE", "company": "Reliance Industries Limited", "market": "IN", "exchange": "NSE"},
    "reliance industries": {"symbol": "RELIANCE", "company": "Reliance Industries Limited", "market": "IN", "exchange": "NSE"},
    "reliance industries limited": {"symbol": "RELIANCE", "company": "Reliance Industries Limited", "market": "IN", "exchange": "NSE"},
    "reliance.ns": {"symbol": "RELIANCE", "company": "Reliance Industries Limited", "market": "IN", "exchange": "NSE"},
    "tcs": {"symbol": "TCS", "company": "Tata Consultancy Services Limited", "market": "IN", "exchange": "NSE"},
    "tcs.ns": {"symbol": "TCS", "company": "Tata Consultancy Services Limited", "market": "IN", "exchange": "NSE"},
    "infosys": {"symbol": "INFY", "company": "Infosys Limited", "market": "IN", "exchange": "NSE"},
    "infy": {"symbol": "INFY", "company": "Infosys Limited", "market": "IN", "exchange": "NSE"},
    "infy.ns": {"symbol": "INFY", "company": "Infosys Limited", "market": "IN", "exchange": "NSE"},
    "hdfc bank": {"symbol": "HDFCBANK", "company": "HDFC Bank Limited", "market": "IN", "exchange": "NSE"},
    "hdfcbank": {"symbol": "HDFCBANK", "company": "HDFC Bank Limited", "market": "IN", "exchange": "NSE"},
    "hdfcbank.ns": {"symbol": "HDFCBANK", "company": "HDFC Bank Limited", "market": "IN", "exchange": "NSE"},
}

_alpaca = AlpacaProvider()
_nse = NSEProvider()


def resolve_market(symbol: str, market: str | None = None, exchange: str | None = None):
    query = symbol.strip().casefold()
    explicit = (market or "").strip().upper()
    exchange = (exchange or "").strip().upper()
    identity = IN_IDENTITIES.get(query) or US_IDENTITIES.get(query)
    if identity:
        if explicit and explicit not in (identity["market"], "INDIA" if identity["market"] == "IN" else "USA"):
            raise StockProviderError(f"{symbol} resolves to {identity['market']} market, not {explicit}.")
        if exchange and exchange not in (identity["exchange"], "NSE" if identity["market"] == "IN" else identity["exchange"]):
            raise StockProviderError(f"{symbol} resolves to exchange {identity['exchange']}, not {exchange}.")
        return {**identity, "source_market_key": query}
    if explicit in ("IN", "INDIA") or exchange in ("NSE", "NSECM"):
        normalized = re.sub(r"\.NS$", "", symbol.strip(), flags=re.I).upper()
        if not re.fullmatch(r"[A-Z0-9&-]{1,20}", normalized):
            raise StockProviderError("Enter a valid NSE-listed equity symbol.")
        return {"symbol": normalized, "company": None, "market": "IN", "exchange": "NSE", "source_market_key": ""}
    if explicit in ("US", "USA") or exchange in ("NASDAQ", "NYSE", "AMEX", "ARCA"):
        normalized = symbol.strip().upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", normalized):
            raise StockProviderError("Enter a valid US equity symbol.")
        return {"symbol": normalized, "company": None, "market": "US", "exchange": exchange or "US equities", "source_market_key": ""}
    raise StockProviderError("Market is ambiguous. Choose US or NSE, or search a recognized company/ticker.")


def provider_for(identity):
    return _nse if identity["market"] == "IN" else _alpaca


def get_history(symbol, start, end, interval="1Day", market=None, exchange=None):
    identity = resolve_market(symbol, market, exchange)
    provider = provider_for(identity)
    result = provider.get_history(identity["symbol"], start, end, interval)
    result["company"] = identity.get("company")
    result["exchange"] = identity["exchange"]
    return result


def get_intraday(symbol, start, end, interval="1Min", market=None, exchange=None):
    identity = resolve_market(symbol, market, exchange)
    result = provider_for(identity).get_intraday(identity["symbol"], start, end, interval)
    result["company"] = identity.get("company")
    result["exchange"] = identity["exchange"]
    return result


def get_quote(symbol, market=None, exchange=None):
    identity = resolve_market(symbol, market, exchange)
    result = provider_for(identity).get_quote(identity["symbol"])
    result["company"] = identity.get("company")
    result["exchange"] = identity["exchange"]
    return result


def search_symbol(query: str, market: str | None = None):
    choices = []
    errors = []
    targets = [market.upper()] if market else ["US", "IN"]
    for target in targets:
        try:
            if target in ("US", "USA"):
                choices.extend(_alpaca.search_symbol(query))
            elif target in ("IN", "INDIA", "NSE"):
                choices.extend(_nse.search_symbol(query))
            else:
                raise StockProviderError("market must be US or IN/NSE")
        except StockProviderError as exc:
            errors.append(f"{target}: {exc}")
    known = US_IDENTITIES.get(query.strip().casefold()) or IN_IDENTITIES.get(query.strip().casefold())
    if known:
        choices.insert(0, {"symbol": known["symbol"], "company": known["company"], "exchange": known["exchange"],
                           "market": known["market"], "currency": "USD" if known["market"] == "US" else "INR"})
    unique = {}
    for item in choices:
        if item.get("symbol"):
            unique[(item["market"], item["symbol"])] = item
    return {"candidates": list(unique.values())[:10], "provider_errors": errors}


def legacy_history_frame(ticker: str, period="1y", start: date | None = None, end: date | None = None,
                        market: str | None = None, exchange: str | None = None):
    import pandas as pd
    from backend.services.stocks import HISTORY_PERIODS, StockDataError
    if start is None and period not in HISTORY_PERIODS:
        raise StockDataError("Choose a supported historical period.")
    if start is None:
        days = {"1mo": 31, "3mo": 92, "6mo": 183, "1y": 366, "2y": 731, "5y": 1827}[period]
        end = date.today()
        start = end - timedelta(days=days)
    try:
        result = get_history(ticker, start, end, "1Day", market, exchange)
    except StockProviderError as exc:
        raise StockDataError(str(exc)) from exc
    bars = result["bars"]
    if not bars:
        raise StockDataError(f"No historical prices were returned for {result['symbol']}.")
    frame = pd.DataFrame(bars)
    frame["date"] = pd.to_datetime(frame["timestamp"], utc=True)
    if result["market"] == "IN":
        frame["date"] = frame["date"].dt.tz_convert("Asia/Kolkata")
    frame = frame.set_index("date").drop(columns=["timestamp"])
    frame["daily_change"] = frame["close"].diff()
    frame["adjusted_close"] = frame["close"]
    frame["daily_change_pct"] = frame["close"].pct_change().mul(100)
    frame.attrs["provider_metadata"] = {k: result[k] for k in ("market", "exchange", "currency", "source", "is_delayed", "timestamp", "interval", "delay_status", "feed_coverage") if k in result}
    return frame
