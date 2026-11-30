from datetime import date
import joblib
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services.stocks import (
    StockDataError,
    fetch_stock_history,
    find_company_ticker_candidates,
)
from backend.training.stock_direction import MODEL_PATH as DIRECTION_MODEL_PATH, REPORT_PATH, predict_direction

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


class HistoryRequest(BaseModel):
    ticker: str
    period: str = "1y"
    start: date | None = None
    end: date | None = None


class SearchRequest(BaseModel):
    query: str


@router.post("/history")
def history(request: HistoryRequest):
    try:
        prices = fetch_stock_history(request.ticker, request.period, request.start, request.end)
        rows = []
        for index, row in prices.reset_index().iterrows():
            item = {"date": str(row["date"].date())}
            item.update({key: (None if _is_nan(value) else float(value)) for key, value in row.items() if key != "date"})
            rows.append(item)
        latest = rows[-1] if rows else None
        return {"ticker": request.ticker.strip().upper(), "rows": rows, "latest": latest}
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
        return {"candidates": find_company_ticker_candidates(request.query)}
    except StockDataError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/direction")
def direction(request: SearchRequest):
    try:
        history = fetch_stock_history(request.query, "1y")
        model = joblib.load(DIRECTION_MODEL_PATH)
        label, probability = predict_direction(model, history)
        import json
        report = json.loads(REPORT_PATH.read_text(encoding="utf-8")) if REPORT_PATH.exists() else {}
        eligible = report.get("beats_majority_baseline") is True
        return {
            "ticker": request.query.strip().upper(),
            "estimate": label if eligible else None,
            "probability": probability if eligible else None,
            "eligible": eligible,
            "status": report.get("model_status", "experimental"),
            "disclaimer": "Experimental price-only estimate. Not investment advice.",
        }
    except (StockDataError, OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
