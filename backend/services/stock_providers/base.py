from __future__ import annotations

from datetime import date, datetime
from typing import Any, Protocol


class StockProviderError(RuntimeError):
    pass


class UnsupportedMarketOperation(StockProviderError):
    pass


class StockProvider(Protocol):
    def get_history(self, symbol: str, start: date | datetime | None, end: date | datetime | None, interval: str) -> dict[str, Any]: ...
    def get_intraday(self, symbol: str, start: datetime | None, end: datetime | None, interval: str) -> dict[str, Any]: ...
    def get_quote(self, symbol: str) -> dict[str, Any]: ...
    def search_symbol(self, query: str) -> list[dict[str, Any]]: ...
