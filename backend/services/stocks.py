import re
from collections import defaultdict
from datetime import date
from typing import Sequence

import pandas as pd
import numpy as np
from backend.services.stock_providers.stock_router import legacy_history_frame, search_symbol

from backend.models.article import Article

HISTORY_PERIODS = ("1mo", "3mo", "6mo", "1y", "2y", "5y")
_SENTIMENT_SCORE = {"negative": -1, "neutral": 0, "positive": 1}

# Curated identities prevent ambiguous company/ticker resolution across exchanges.
COMPANY_IDENTITIES = {
    "aapl": {"name": "Apple Inc.", "ticker": "AAPL", "aliases": ["Apple", "Apple Inc"]},
    "apple": {"name": "Apple Inc.", "ticker": "AAPL", "aliases": ["Apple", "Apple Inc"]},
    "msft": {"name": "Microsoft Corporation", "ticker": "MSFT", "aliases": ["Microsoft"]},
    "microsoft": {"name": "Microsoft Corporation", "ticker": "MSFT", "aliases": ["Microsoft"]},
    "reliance industries": {"name": "Reliance Industries Limited", "ticker": "RELIANCE.NS", "aliases": ["Reliance Industries", "RIL"]},
    "reliance industries limited": {"name": "Reliance Industries Limited", "ticker": "RELIANCE.NS", "aliases": ["Reliance Industries", "RIL"]},
    "reliance.ns": {"name": "Reliance Industries Limited", "ticker": "RELIANCE.NS", "aliases": ["Reliance Industries", "RIL"]},
}


def resolve_company_identity(query: str) -> dict[str, object] | None:
    """Resolve a known name/ticker; unknown names require candidate selection."""
    cleaned = query.strip()
    known = COMPANY_IDENTITIES.get(cleaned.casefold())
    if known:
        return {**known, "aliases": list(known["aliases"])}
    candidates = find_company_ticker_candidates(cleaned)
    exact = [item for item in candidates if item["symbol"].casefold() == cleaned.casefold()]
    if len(exact) == 1:
        selected = exact[0]
        return {"name": selected["name"], "ticker": selected["symbol"], "aliases": [cleaned], "candidates": candidates}
    return None


class StockDataError(ValueError):
    pass


def find_company_ticker_candidates(company: str, market: str | None = None) -> list[dict[str, str]]:
    """Search Alpaca/NSE and return candidates with explicit market metadata."""
    query = company.strip()
    if not query:
        return []
    try:
        result = search_symbol(query, market)
    except Exception as exc:
        raise StockDataError(f"Symbol search failed ({type(exc).__name__}).") from exc
    candidates = result["candidates"]
    if not candidates and result["provider_errors"]:
        raise StockDataError("; ".join(result["provider_errors"]))
    return [{"symbol": item["symbol"], "name": item.get("company") or item["symbol"],
             "exchange": item.get("exchange", "Unknown"), "market": item["market"],
             "currency": item.get("currency", "USD" if item["market"] == "US" else "INR")} for item in candidates]


def fetch_stock_history(
    ticker: str,
    period: str = "1y",
    start: date | None = None,
    end: date | None = None,
    market: str | None = None,
    exchange: str | None = None,
) -> pd.DataFrame:
    symbol = ticker.strip().upper()
    if (start is None) != (end is None):
        raise StockDataError("Choose both a start and end date.")
    if start is not None and end is not None and start > end:
        raise StockDataError("The start date must be on or before the end date.")
    if start is None and period not in HISTORY_PERIODS:
        raise StockDataError("Choose a supported historical period.")

    try:
        return legacy_history_frame(symbol, period, start, end, market, exchange)
    except StockDataError:
        raise


def match_articles_to_company(
    articles: Sequence[Article],
    ticker: str,
    company_name: str = "",
) -> list[Article]:
    terms = [term.strip() for term in (ticker, company_name) if term.strip()]
    patterns = [
        re.compile(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", re.I)
        for term in terms
    ]
    exact_names = {term.casefold() for term in terms}

    matched = []
    for article in articles:
        if article.company and article.company.casefold() in exact_names:
            matched.append(article)
            continue
        text = f"{article.title} {article.content or ''}"
        if any(pattern.search(text) for pattern in patterns):
            matched.append(article)
    return matched


def aggregate_daily_sentiment(
    articles: Sequence[Article],
    sentiments: Sequence[str],
) -> list[dict[str, date | float | int]]:
    if len(articles) != len(sentiments):
        raise ValueError("Each article must have exactly one sentiment label.")

    daily: dict[date, list[int]] = defaultdict(list)
    for article, sentiment in zip(articles, sentiments):
        if sentiment not in _SENTIMENT_SCORE:
            raise ValueError(f"Unsupported sentiment label: {sentiment}")
        if article.published_at:
            daily[article.published_at.date()].append(_SENTIMENT_SCORE[sentiment])

    return [
        {
            "date": day,
            "average_sentiment": sum(scores) / len(scores),
            "article_count": len(scores),
        }
        for day, scores in sorted(daily.items())
    ]


def compare_sentiment_to_returns(
    daily_sentiment: Sequence[dict], prices: pd.DataFrame,
) -> dict:
    """Pearson correlation of same-date mean article tone and daily close returns."""
    if "close" not in prices:
        return {"method": "Pearson correlation; daily mean FinBERT tone (-1/0/1) vs close-to-close return", "sample_size": 0, "date_range": None, "correlation": None, "warning": "Closing prices unavailable. Correlation does not establish causation."}
    returns = pd.to_numeric(prices["close"], errors="coerce").pct_change()
    price_by_day = {idx.date(): float(value) for idx, value in returns.items() if pd.notna(value)}
    pairs = [
        (float(item["average_sentiment"]), price_by_day[item["date"]])
        for item in daily_sentiment
        if item["date"] in price_by_day and item.get("article_count", 0) > 0
    ]
    result = {"method": "Pearson correlation; daily mean FinBERT tone (-1/0/1) vs close-to-close return", "sample_size": len(pairs), "date_range": None, "correlation": None, "warning": "Correlation does not establish causation; this is descriptive historical analysis."}
    if pairs:
        days = sorted(item["date"] for item in daily_sentiment if item["date"] in price_by_day)
        result["date_range"] = {"start": days[0], "end": days[-1]}
    if len(pairs) >= 3:
        left, right = zip(*pairs)
        if np.std(left) > 0 and np.std(right) > 0:
            result["correlation"] = float(np.corrcoef(left, right)[0, 1])
    if len(pairs) >= 3:
        lagged = []
        sentiment_by_day = {item["date"]: float(item["average_sentiment"]) for item in daily_sentiment}
        sorted_days = sorted(price_by_day)
        for previous, current in zip(sorted_days, sorted_days[1:]):
            if previous in sentiment_by_day and current in price_by_day:
                lagged.append((sentiment_by_day[previous], price_by_day[current]))
        result["lagged_sample_size"] = len(lagged)
        result["lagged_correlation"] = None
        if len(lagged) >= 3 and np.std([x[0] for x in lagged]) > 0 and np.std([x[1] for x in lagged]) > 0:
            result["lagged_correlation"] = float(np.corrcoef(*zip(*lagged))[0, 1])
    if len(pairs) < 3:
        result["warning"] += " At least three matching dates are required."
    return result
