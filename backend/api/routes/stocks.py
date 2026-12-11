from datetime import date
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime, timezone, timedelta

from backend.services.stocks import (
    StockDataError,
    fetch_stock_history,
    find_company_ticker_candidates,
)
from backend.services.stock_providers.base import StockProviderError
from backend.services.stock_providers.stock_router import get_intraday, get_quote

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


class HistoryRequest(BaseModel):
    ticker: str
    period: str = "1y"
    start: date | None = None
    end: date | None = None
    market: str | None = None
    exchange: str | None = None


class SearchRequest(BaseModel):
    query: str
    market: str | None = None


class IntradayRequest(BaseModel):
    ticker: str
    interval: str = "1Min"
    start: datetime | None = None
    end: datetime | None = None
    market: str | None = None
    exchange: str | None = None


class QuoteRequest(BaseModel):
    ticker: str
    market: str | None = None
    exchange: str | None = None


@router.post("/history")
def history(request: HistoryRequest):
    try:
        prices = fetch_stock_history(request.ticker, request.period, request.start, request.end, request.market, request.exchange)
        rows = []
        for index, row in prices.reset_index().iterrows():
            item = {"date": str(row["date"].date())}
            item.update({key: (None if _is_nan(value) else float(value)) for key, value in row.items() if key != "date"})
            rows.append(item)
        latest = rows[-1] if rows else None
        metadata = prices.attrs.get("provider_metadata", {})
        return {"ticker": request.ticker.strip().upper(), "rows": rows, "latest": latest, **metadata}
    except StockDataError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _is_nan(value):
    if value is None:
        return True
    try:
        import math
        return math.isnan(float(value))
    except (TypeError, ValueError):
        return False


@router.post("/search")
def search(request: SearchRequest):
    try:
        return {"candidates": find_company_ticker_candidates(request.query, request.market)}
    except (StockDataError, StockProviderError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/intraday")
def intraday(request: IntradayRequest):
    if (request.start is None) != (request.end is None):
        raise HTTPException(status_code=400, detail="Choose both an intraday start and end time.")
    try:
        end = request.end or datetime.now(timezone.utc)
        start = request.start or end - timedelta(days=1)
        if start >= end:
            raise StockProviderError("The intraday start must be before the end.")
        return get_intraday(request.ticker, start, end, request.interval, request.market, request.exchange)
    except (StockDataError, StockProviderError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/quote")
def quote(request: QuoteRequest):
    try:
        return get_quote(request.ticker, request.market, request.exchange)
    except (StockDataError, StockProviderError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
