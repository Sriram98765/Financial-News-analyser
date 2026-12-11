import os
from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Body, HTTPException
from pydantic import BaseModel, Field

from backend.nlp.finbert import FinBERTError, load_finbert_model, predict_finbert_predictions
from backend.services.news import fetch_news, fetch_company_news, company_relevance, newsdata_health
from backend.services.stocks import (
    StockDataError, aggregate_daily_sentiment, fetch_stock_history,
    match_articles_to_company, find_company_ticker_candidates, compare_sentiment_to_returns,
    resolve_company_identity,
)
from backend.services.stock_providers.base import StockProviderError
from backend.services.stock_providers.stock_router import get_intraday, get_quote

router = APIRouter(prefix="/api/news", tags=["news"])
_finbert_model = None
_sentiment_cache: dict[str, dict] = {}
company_router = APIRouter(prefix="/api/company", tags=["company"])


class InsightsRequest(BaseModel):
    company: str = Field(min_length=1, max_length=120)
    ticker: str | None = None
    start: date | None = None
    end: date | None = None
    period: str = "6mo"
    chart_mode: str = "historical"
    interval: str = "5Min"


@router.post("/fetch")
def fetch(provider: str | None = Body(default=None, embed=True)):
    try:
        result = fetch_news(provider=provider)
        return {
            "articles": [article.model_dump(mode="json") for article in result.articles],
            "errors": result.errors,
            "provider": result.provider,
            "sources": result.sources or [],
            "fetched_at": datetime.now(timezone.utc),
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"News fetch failed ({type(exc).__name__}).") from exc


@router.get("/status")
def status():
    provider = os.getenv("NEWS_PROVIDER", "rss").strip().lower()
    return {
        "provider": provider,
        "rss_configured": bool(os.getenv("RSS_FEEDS", "").strip()),
        "newsapi_configured": bool(os.getenv("NEWS_API_KEY", "").strip()),
        "newsdata_configured": bool(os.getenv("NEWSDATA_API_KEY", "").strip()),
        "newsdata": newsdata_health(),
    }


@router.post("/insights")
def company_insights(request: InsightsRequest):
    global _finbert_model
    company = request.company.strip()
    ticker_input = (request.ticker or "").strip().upper()
    if (request.start is None) != (request.end is None):
        raise HTTPException(status_code=400, detail="Choose both a start and end date.")
    identity = resolve_company_identity(ticker_input or company)
    if identity is None:
        candidates = find_company_ticker_candidates(company)
        return {"company": {"name": company, "ticker": None}, "ticker": None, "candidates": candidates,
                "prices": [], "stock_history": [], "articles": [], "news": [], "sentiment": [],
                "sentiment_summary": {"positive": 0, "neutral": 0, "negative": 0},
                "provider_status": [], "sources": [], "warnings": ["Company could not be resolved confidently; select a candidate."],
                "fetched_at": datetime.now(timezone.utc)}
    ticker = str(identity["ticker"])
    if ticker_input and ticker_input != ticker:
        raise HTTPException(status_code=400, detail="The selected ticker does not match the resolved company.")
    name, aliases = str(identity["name"]), list(identity.get("aliases", []))
    warnings = []
    rows = []
    prices = None
    stock_metadata = {}
    quote = None
    period = {"1M": "1mo", "3M": "3mo", "6M": "6mo", "1Y": "1y"}.get(request.period.upper(), request.period)
    if request.chart_mode not in {"historical", "intraday"}:
        raise HTTPException(status_code=400, detail="Choose historical or intraday chart mode.")
    if request.chart_mode == "historical":
        try:
            prices = fetch_stock_history(ticker, period, request.start, request.end)
            stock_metadata = prices.attrs.get("provider_metadata", {})
            for _, row in prices.reset_index().iterrows():
                item = {"date": str(row["date"].date())}
                item.update({key: (None if _is_missing(value) else float(value)) for key, value in row.items() if key != "date"})
                rows.append(item)
        except StockDataError as exc:
            warnings.append(f"Stock history unavailable: {exc}")
    else:
        if request.interval not in {"1Min", "5Min", "15Min", "1Hour"}:
            raise HTTPException(status_code=400, detail="Choose 1Min, 5Min, 15Min or 1Hour.")
        try:
            end_time = datetime.now(timezone.utc)
            start_time = end_time - timedelta(days=1)
            result = get_intraday(ticker, start_time, end_time, request.interval)
            stock_metadata = {key: result.get(key) for key in ("market", "exchange", "currency", "source", "is_delayed", "timestamp", "interval", "delay_status", "feed_coverage")}
            rows = [{**bar, "date": bar.get("timestamp")} for bar in result.get("bars", [])]
            if not rows:
                warnings.append("Intraday provider returned no bars for this time range.")
        except StockProviderError as exc:
            warnings.append(f"Intraday data unavailable: {exc}")
    try:
        quote_result = get_quote(ticker)
        quote = {"values": quote_result.get("quote"), "source": quote_result.get("source"),
                 "market": quote_result.get("market"), "exchange": quote_result.get("exchange"),
                 "currency": quote_result.get("currency"), "timestamp": quote_result.get("timestamp"),
                 "is_delayed": quote_result.get("is_delayed"), "delay_status": quote_result.get("delay_status"),
                 "feed_coverage": quote_result.get("feed_coverage")}
    except StockProviderError as exc:
        warnings.append(f"Latest quote unavailable: {exc}")

    matched, provider_status, provider_errors = fetch_company_news(name, ticker, aliases, request.start, request.end)
    warnings.extend(provider_errors)
    predictions = []
    try:
        if matched:
            if _finbert_model is None:
                _finbert_model = load_finbert_model()
            import hashlib
            for article in matched:
                text = f"{article.title}. {article.content or ''}"[:4000]
                cache_key = hashlib.sha256(text.casefold().encode()).hexdigest()
                if cache_key not in _sentiment_cache:
                    _sentiment_cache[cache_key] = predict_finbert_predictions(_finbert_model, [text])[0]
                predictions.append(_sentiment_cache[cache_key])
    except (FinBERTError, OSError, ValueError) as exc:
        warnings.append(f"FinBERT unavailable ({type(exc).__name__}); news is shown without sentiment.")
    articles = []
    for index, article in enumerate(matched):
        prediction = predictions[index] if index < len(predictions) else {}
        _, reason = company_relevance(article, name, ticker, aliases)
        articles.append({**article.model_dump(mode="json"), "sentiment": prediction.get("label"),
                         "sentiment_score": prediction.get("score"), "relevance_reason": reason})
    sentiment = aggregate_daily_sentiment(matched, [p["label"] for p in predictions]) if len(predictions) == len(matched) else []
    comparison = compare_sentiment_to_returns(sentiment, prices) if sentiment and prices is not None and request.chart_mode == "historical" else {
        "method": "Pearson correlation; daily mean FinBERT tone (-1/0/1) vs close-to-close return",
        "sample_size": 0, "date_range": None, "correlation": None,
        "warning": "Insufficient matched sentiment and return data. Correlation does not establish causation."}
    summary = {label: sum(a["sentiment"] == label for a in articles) for label in ("positive", "neutral", "negative")}
    updated = datetime.now(timezone.utc)
    return {"company": {"name": name, "ticker": ticker}, "ticker": ticker, "candidates": [],
            "prices": rows, "stock_history": rows, "articles": articles, "news": articles, "sentiment": sentiment,
            "sentiment_summary": summary, "provider": "company-scoped multi-source", "provider_status": provider_status,
            "sources": provider_status, "fetched_at": updated, "last_updated": updated, "warnings": warnings,
            "comparison": comparison, "quote": quote, "stock_metadata": stock_metadata,
            "chart_mode": request.chart_mode, "interval": request.interval if request.chart_mode == "intraday" else "1Day"}


@company_router.post("/insights")
def company_insights_alias(request: InsightsRequest):
    return company_insights(request)


def _is_missing(value):
    if value is None:
        return True
    try:
        import math
        return math.isnan(float(value))
    except (TypeError, ValueError):
        return False
