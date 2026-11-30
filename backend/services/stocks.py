import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Sequence

import pandas as pd
import yfinance as yf
from curl_cffi.requests.exceptions import RequestException
from yfinance.exceptions import YFException

from backend.models.article import Article

ROOT = Path(__file__).resolve().parents[2]
HISTORY_PERIODS = ("1mo", "3mo", "6mo", "1y", "2y", "5y")
_TICKER_RE = re.compile(r"(?=.*[A-Z0-9])[A-Z0-9.^=-]{1,20}")
_SENTIMENT_SCORE = {"negative": -1, "neutral": 0, "positive": 1}


class StockDataError(ValueError):
    pass


def find_company_ticker_candidates(company: str) -> list[dict[str, str]]:
    """Find Yahoo Finance equity symbols for a human to review."""
    query = company.strip()
    if not query:
        return []
    try:
        cache_path = ROOT / ".cache" / "yfinance"
        cache_path.mkdir(parents=True, exist_ok=True)
        yf.set_tz_cache_location(str(cache_path))
        results = yf.Search(
            query,
            max_results=8,
            news_count=0,
            lists_count=0,
            include_cb=False,
        ).quotes or []
    except (RequestException, YFException, OSError, ValueError) as exc:
        raise StockDataError(
            f"Ticker search could not be completed ({type(exc).__name__})."
        ) from exc

    candidates = []
    for item in results:
        if not isinstance(item, dict) or item.get("quoteType") != "EQUITY":
            continue
        symbol = item.get("symbol")
        if not isinstance(symbol, str) or not _TICKER_RE.fullmatch(symbol.upper()):
            continue
        candidates.append({
            "symbol": symbol.upper(),
            "name": str(item.get("longname") or item.get("shortname") or "Name unavailable"),
            "exchange": str(item.get("exchDisp") or item.get("exchange") or "Exchange unavailable"),
        })
    return candidates


def fetch_stock_history(
    ticker: str,
    period: str = "1y",
    start: date | None = None,
    end: date | None = None,
) -> pd.DataFrame:
    symbol = ticker.strip().upper()
    if not _TICKER_RE.fullmatch(symbol):
        raise StockDataError("Enter a valid ticker symbol.")
    if (start is None) != (end is None):
        raise StockDataError("Choose both a start and end date.")
    if start is not None and end is not None and start > end:
        raise StockDataError("The start date must be on or before the end date.")
    if start is None and period not in HISTORY_PERIODS:
        raise StockDataError("Choose a supported historical period.")

    try:
        cache_path = ROOT / ".cache" / "yfinance"
        cache_path.mkdir(parents=True, exist_ok=True)
        yf.set_tz_cache_location(str(cache_path))
        options = {"interval": "1d", "auto_adjust": False}
        if start is not None and end is not None:
            options.update(start=start.isoformat(), end=(end + timedelta(days=1)).isoformat())
        else:
            options["period"] = period
        history = yf.Ticker(symbol).history(**options)
    except (RequestException, YFException, OSError, ValueError) as exc:
        raise StockDataError(
            f"Historical prices could not be fetched ({type(exc).__name__})."
        ) from exc

    if history.empty or "Close" not in history:
        raise StockDataError(f"No historical prices were returned for {symbol}.")

    close = pd.to_numeric(history["Close"], errors="coerce").sort_index()
    close = close.dropna()
    if close.empty:
        raise StockDataError(f"No valid closing prices were returned for {symbol}.")

    prices = pd.DataFrame(index=close.index)
    for column in ("Open", "High", "Low", "Close"):
        if column in history:
            prices[column.lower()] = pd.to_numeric(history[column], errors="coerce").reindex(close.index)
    prices["daily_change"] = close.diff()
    adjusted = history["Adj Close"] if "Adj Close" in history else history["Close"]
    prices["adjusted_close"] = pd.to_numeric(adjusted, errors="coerce").reindex(close.index)
    prices["daily_change_pct"] = close.pct_change().mul(100)
    if "Volume" in history:
        prices["volume"] = pd.to_numeric(history["Volume"], errors="coerce").reindex(close.index)
    prices.index.name = "date"
    return prices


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
