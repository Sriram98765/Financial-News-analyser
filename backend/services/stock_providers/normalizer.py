from datetime import datetime, timezone
from typing import Any


INTERVALS = {
    "1Min": ("Minute", 1), "5Min": ("Minute", 5), "15Min": ("Minute", 15),
    "1Hour": ("Hour", 1), "1Day": ("Day", 1),
}


def iso_timestamp(value: Any, market_timezone: str = "UTC") -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        stamp = value
    else:
        raw = str(value).strip().replace("Z", "+00:00")
        try:
            stamp = datetime.fromisoformat(raw)
        except ValueError:
            stamp = None
            for pattern in ("%d-%b-%Y", "%d-%m-%Y", "%Y/%m/%d"):
                try:
                    stamp = datetime.strptime(raw, pattern)
                    break
                except ValueError:
                    pass
            if stamp is None:
                return None
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_bar(value: Any) -> dict[str, Any]:
    def get(*names):
        for name in names:
            if isinstance(value, dict) and name in value:
                return value[name]
            if hasattr(value, name):
                return getattr(value, name)
        return None
    return {
        "timestamp": iso_timestamp(get("timestamp", "time", "date")),
        "open": _number(get("open", "o")), "high": _number(get("high", "h")),
        "low": _number(get("low", "l")), "close": _number(get("close", "c")),
        "volume": _number(get("volume", "v"), integer=True),
    }


def normalize_response(*, symbol: str, company: str | None, exchange: str, market: str,
                       currency: str, interval: str, source: str, data_type: str,
                       is_delayed: bool, bars: list[dict[str, Any]], quote=None) -> dict[str, Any]:
    return {"symbol": symbol, "company": company, "exchange": exchange, "market": market,
            "currency": currency, "interval": interval, "source": source,
            "data_type": data_type, "is_delayed": is_delayed,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "bars": bars, "quote": quote}


def _number(value, integer=False):
    if value is None:
        return None
    try:
        result = float(value)
        return int(result) if integer else result
    except (TypeError, ValueError):
        return None
