import asyncio
import json
import os
import re
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from backend.services.stock_providers.base import StockProviderError, UnsupportedMarketOperation
from backend.services.stock_providers.cache import stock_cache
from backend.services.stock_providers.normalizer import normalize_bar, normalize_response

NSE_BHAVCOPY_DEFAULT = "https://mcp.nseindia.in/bhavcopy/cm/mcp"
NSE_CM_DEFAULT = "https://mcp.nseindia.in/cmmkt/mcp"


class NSEProvider:
    """NSE provider using the official MCP Python client over Streamable HTTP."""

    def _url(self, market=False):
        env_name = "NSE_CM_MCP_URL" if market else "NSE_BHAVCOPY_MCP_URL"
        default = NSE_CM_DEFAULT if market else NSE_BHAVCOPY_DEFAULT
        return os.getenv(env_name, default).strip()

    async def _discover(self, url):
        try:
            from mcp import Client
        except ImportError as exc:
            raise StockProviderError("Install the MCP Python SDK to connect to NSE MCP services.") from exc
        try:
            async with Client(url) as client:
                tools, cursor = [], None
                while True:
                    result = await client.list_tools(cursor=cursor)
                    tools.extend(result.tools)
                    if result.next_cursor is None:
                        break
                    cursor = result.next_cursor
                return [{"name": item.name, "description": item.description or "", "inputSchema": item.input_schema or {}}
                        for item in tools]
        except Exception as exc:
            raise StockProviderError(f"NSE MCP connection failed ({type(exc).__name__}).") from exc

    async def _call(self, url, tool_name, arguments):
        from mcp import Client
        async with Client(url) as client:
            tool = None
            cursor = None
            while True:
                page = await client.list_tools(cursor=cursor)
                tool = next((item for item in page.tools if item.name == tool_name), tool)
                if tool or page.next_cursor is None:
                    break
                cursor = page.next_cursor
            if tool is None:
                raise UnsupportedMarketOperation(f"NSE MCP tool '{tool_name}' is no longer available.")
            schema = tool.input_schema or {"type": "object", "properties": {}}
            try:
                from jsonschema import validate
                validate(arguments, schema)
            except ImportError:
                _validate_basic(arguments, schema)
            except Exception as exc:
                raise StockProviderError(f"Arguments do not match the discovered NSE tool schema: {exc}") from exc
            result = await client.call_tool(tool_name, arguments)
            if result.is_error:
                raise StockProviderError(f"NSE MCP tool '{tool_name}' returned an error.")
            if result.structured_content is not None:
                return result.structured_content
            texts = [c.text for c in (result.content or []) if getattr(c, "text", None)]
            if len(texts) == 1:
                try:
                    return json.loads(texts[0])
                except json.JSONDecodeError:
                    return texts[0]
            return texts

    def discover_tools(self, market=False):
        url = self._url(market)
        try:
            return asyncio.run(self._discover(url))
        except RuntimeError as exc:
            if "asyncio.run()" in str(exc):
                raise StockProviderError("NSE MCP client cannot run inside an active event loop.") from exc
            raise

    def _select(self, operation: str, market=False):
        tools = self.discover_tools(market)
        patterns = {
            "history": ("histor", "history", "bhavcopy", "ohlcv", "price history"),
            "intraday": ("intraday", "minute bars", "interval bars", "intraday bars"),
            "quote": ("quote", "live", "market price", "last traded"),
            "search": ("search", "symbol", "stock name"),
        }[operation]
        candidates = []
        for tool in tools:
            text = f"{tool['name']} {tool['description']}".casefold()
            score = sum(2 if term in tool["name"].casefold() else 1 for term in patterns if term in text)
            schema_text = json.dumps(tool["inputSchema"]).casefold()
            if operation == "history" and not any(k in schema_text for k in ("symbol", "ticker", "company")):
                score = 0
            if operation == "intraday":
                interval_props = any(token in name.casefold() for name in tool["inputSchema"].get("properties", {})
                                     for token in ("interval", "timeframe", "resolution"))
                named_intraday = any(token in tool["name"].casefold() for token in ("intraday", "minute_bars", "ohlcv_bars"))
                if not interval_props or not named_intraday:
                    score = 0
            if operation == "quote" and not any(k in text for k in ("quote", "live", "last traded")):
                score = 0
            if score:
                candidates.append((score, tool))
        return max(candidates, key=lambda item: item[0])[1] if candidates else None

    @staticmethod
    def _arguments(tool, symbol=None, query=None, start=None, end=None, interval=None):
        schema = tool["inputSchema"] or {}
        properties = schema.get("properties", {})
        args = {}
        for name, spec in properties.items():
            key = name.casefold()
            if any(token in key for token in ("symbol", "ticker", "stock")) and symbol is not None:
                args[name] = symbol
            elif any(token in key for token in ("query", "search", "company", "name")) and query is not None:
                args[name] = query
            elif key in ("from", "start", "start_date", "from_date", "date_from") and start is not None:
                args[name] = start.isoformat()
            elif key in ("to", "end", "end_date", "to_date", "date_to") and end is not None:
                args[name] = end.isoformat()
            elif key in ("enddate", "end_date") and end is not None:
                args[name] = end.isoformat()
            elif key in ("months", "month", "lookback_months"):
                if start is not None and end is not None:
                    args[name] = max(1, min(3, (end - start).days // 30 + 1))
                else:
                    args[name] = 3
            elif any(token in key for token in ("interval", "timeframe", "resolution")) and interval:
                args[name] = interval
            elif spec.get("type") == "boolean":
                continue
        required = schema.get("required", [])
        missing = [name for name in required if name not in args]
        if missing:
            raise UnsupportedMarketOperation(f"NSE tool '{tool['name']}' requires unsupported arguments: {', '.join(missing)}.")
        return args

    def _execute(self, tool, market=False, **values):
        if not tool:
            raise UnsupportedMarketOperation("NSE MCP does not expose a tool for this operation.")
        args = self._arguments(tool, **values)
        try:
            return asyncio.run(self._call(self._url(market), tool["name"], args))
        except (StockProviderError, UnsupportedMarketOperation):
            raise
        except RuntimeError as exc:
            if "asyncio.run()" in str(exc):
                raise StockProviderError("NSE MCP client cannot run inside an active event loop.") from exc
            raise StockProviderError(f"NSE MCP request failed ({type(exc).__name__}).") from exc
        except Exception as exc:
            raise StockProviderError(f"NSE MCP request failed ({type(exc).__name__}).") from exc

    def get_history(self, symbol: str, start=None, end=None, interval="1Day"):
        if interval != "1Day":
            raise UnsupportedMarketOperation("NSE Bhavcopy MCP supports daily history; requested interval is not supported.")
        key = f"nse:history:{symbol}:{start}:{end}:{interval}"
        cached = stock_cache.get(key)
        if cached is not None:
            return cached
        tool = self._select("history", market=False)
        if not tool:
            raise UnsupportedMarketOperation("NSE Bhavcopy MCP does not expose daily historical OHLCV data.")
        end_date = end.date() if isinstance(end, datetime) else end or datetime.now(ZoneInfo("Asia/Kolkata")).date()
        start_date = start.date() if isinstance(start, datetime) else start or (end_date.replace(year=end_date.year - 1))
        output = []
        cursor_end = end_date
        seen_cursor = set()
        for _ in range(24):
            payload = self._execute(tool, symbol=symbol, start=start_date, end=cursor_end)
            output.extend(self._normalize_nse_bar(item) for item in _bars_from(payload))
            next_end = _next_end_date(payload)
            if not next_end or next_end in seen_cursor or next_end <= start_date:
                break
            seen_cursor.add(next_end)
            cursor_end = next_end
        output = [item for item in output if item["timestamp"] and start_date.isoformat() <= _local_nse_day(item["timestamp"]) <= end_date.isoformat()]
        unique = {item["timestamp"]: item for item in output}
        output = [unique[key] for key in sorted(unique)]
        result = normalize_response(symbol=symbol, company=None, exchange="NSE", market="IN", currency="INR",
                                    interval=interval, source="NSE Bhavcopy MCP", data_type="historical",
                                    is_delayed=False, bars=output)
        result["delay_status"] = "End-of-day Bhavcopy data; this is not a live price feed."
        result["feed_coverage"] = "NSE daily Bhavcopy for exchange-listed symbols."
        stock_cache.set(key, result, 21600)
        return result

    def get_intraday(self, symbol: str, start=None, end=None, interval="1Min"):
        key = f"nse:intraday:{symbol}:{start}:{end}:{interval}"
        cached = stock_cache.get(key)
        if cached is not None:
            return cached
        tool = self._select("intraday", market=True)
        if not tool:
            raise UnsupportedMarketOperation("NSE CM Market MCP does not expose intraday bars; no intraday data was fabricated.")
        payload = self._execute(tool, market=True, symbol=symbol, start=start, end=end, interval=interval)
        result = normalize_response(symbol=symbol, company=None, exchange="NSE", market="IN", currency="INR",
                                    interval=interval, source="NSE CM Market MCP", data_type="intraday",
                                    is_delayed=True, bars=[self._normalize_nse_bar(item) for item in _bars_from(payload)])
        result["delay_status"] = "NSE describes CM Market data as about 1–3 minutes behind trading."
        stock_cache.set(key, result, 60)
        return result

    def get_quote(self, symbol: str):
        key = f"nse:quote:{symbol}"
        cached = stock_cache.get(key)
        if cached is not None:
            return cached
        tool = self._select("quote", market=True)
        payload = self._execute(tool, market=True, symbol=symbol)
        raw = payload if isinstance(payload, dict) else {"value": payload}
        stock = raw.get("stock", raw) if isinstance(raw, dict) else raw
        quote = raw
        if isinstance(stock, dict):
            quote = {"symbol": _first(stock, "symbol", "SYMBOL") or symbol,
                     "last_price": _first(stock, "lastTradedPrice", "ltp", "LTP", "close", "CLOSE"),
                     "open": _first(stock, "openPrice", "open", "OPEN"),
                     "high": _first(stock, "highPrice", "high", "HIGH"),
                     "low": _first(stock, "lowPrice", "low", "LOW"),
                     "previous_close": _first(stock, "preClosePrice", "previousClose", "prevClose"),
                     "change": _first(stock, "change", "CHANGEPCT"),
                     "change_pct": _first(stock, "perChange", "changePercent", "pChange"),
                     "volume": _first(stock, "totalTradedVolume", "volume", "VOLUME"),
                     "updated_at": _first(raw, "updatedAt", "timestamp")}
        result = normalize_response(symbol=symbol, company=None, exchange="NSE", market="IN", currency="INR",
                                  interval="quote", source="NSE CM Market MCP", data_type="quote",
                                  is_delayed=True, bars=[], quote=quote)
        result["delay_status"] = "NSE CM Market quote; delayed about 1–3 minutes according to NSE."
        if quote.get("updated_at"):
            result["timestamp"] = quote["updated_at"]
        stock_cache.set(key, result, 20)
        return result

    def search_symbol(self, query: str):
        tool = self._select("search", market=False)
        if tool:
            payload = self._execute(tool, query=query)
            if isinstance(payload, dict):
                records = next((payload[key] for key in ("results", "matches", "symbols", "data")
                                if isinstance(payload.get(key), list)), [])
            else:
                records = _bars_from(payload)
            normalized = []
            for item in records:
                if isinstance(item, str):
                    symbol, company = item, ""
                elif isinstance(item, dict):
                    symbol = _first(item, "symbol", "ticker", "SYMBOL")
                    company = _first(item, "company", "name", "companyName", "NAME") or ""
                else:
                    continue
                if symbol:
                    normalized.append({"symbol": str(symbol), "company": str(company), "exchange": "NSE", "market": "IN", "currency": "INR"})
            return normalized
        return []

    @staticmethod
    def _normalize_nse_bar(item):
        mapped = {"timestamp": _first(item, "timestamp", "date", "tradeDate", "CH_TIMESTAMP", "TIMESTAMP"),
                  "open": _first(item, "open", "openPrice", "OPEN_PRICE", "OPEN"),
                  "high": _first(item, "high", "highPrice", "HIGH_PRICE", "HIGH"),
                  "low": _first(item, "low", "lowPrice", "LOW_PRICE", "LOW"),
                  "close": _first(item, "close", "closePrice", "CLOSE_PRICE", "CLOSE"),
                  "volume": _first(item, "volume", "totalTradedVolume", "TOTTRDQTY", "VOLUME")}
        # NSE date-only records represent local exchange dates, not UTC midnight.
        if mapped["timestamp"]:
            raw_stamp = mapped["timestamp"]
            if isinstance(raw_stamp, datetime):
                local = raw_stamp
            else:
                try:
                    local = datetime.fromisoformat(str(raw_stamp).replace("Z", "+00:00"))
                except ValueError:
                    local = None
            if local is not None and local.tzinfo is None:
                mapped["timestamp"] = local.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
        return normalize_bar(mapped)


def _bars_from(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise StockProviderError("NSE MCP returned text that could not be normalized into market data.") from exc
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key, value in payload.items():
            if isinstance(value, list) and (not value or isinstance(value[0], dict)):
                return value
            if isinstance(value, dict):
                found = _bars_from(value)
                if found:
                    return found
    return []


def _next_end_date(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            return None
    if isinstance(payload, dict):
        for key, value in payload.items():
            if key.casefold().replace("_", "") in ("nextenddate", "nextcursor") and value:
                try:
                    return date.fromisoformat(str(value)[:10])
                except ValueError:
                    return None
        for value in payload.values():
            found = _next_end_date(value) if isinstance(value, (dict, str)) else None
            if found:
                return found
    return None


def _local_nse_day(timestamp):
    stamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    return stamp.astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat()


def _first(item, *keys):
    return next((item[k] for k in keys if k in item and item[k] is not None), None)


def _validate_basic(arguments, schema):
    required = schema.get("required", [])
    if any(key not in arguments for key in required):
        raise ValueError("required argument missing")
    if any(key not in schema.get("properties", {}) for key in arguments):
        raise ValueError("unknown argument")
