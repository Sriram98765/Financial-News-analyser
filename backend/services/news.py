import os
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Sequence
from urllib.parse import urlsplit, urlunsplit

import feedparser
import httpx
from dotenv import load_dotenv

from backend.models.article import Article
from backend.preprocessing.text import normalize_text

ROOT = Path(__file__).resolve().parents[2]
NEWS_API_URL = "https://newsapi.org/v2/everything"
REQUEST_TIMEOUT_SECONDS = 12
REQUEST_TIMEOUT = httpx.Timeout(REQUEST_TIMEOUT_SECONDS, connect=5.0)


@dataclass
class NewsFetchResult:
    articles: list[Article]
    errors: list[str]
    provider: str


class NewsProviderError(ValueError):
    pass


def _configured_feeds() -> list[str]:
    configured = os.getenv("RSS_FEEDS", "")
    return [feed.strip() for feed in re.split(r"[,;\n]", configured) if feed.strip()]


def _parse_datetime(value: Any) -> datetime | None:
    if isinstance(value, time.struct_time):
        return datetime(*value[:6], tzinfo=timezone.utc)
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def _description(entry: dict[str, Any]) -> str | None:
    summary = entry.get("summary")
    if isinstance(summary, str) and summary:
        return normalize_text(summary) or None
    content = entry.get("content")
    if isinstance(content, list) and content and isinstance(content[0], dict):
        value = content[0].get("value")
        if isinstance(value, str):
            return normalize_text(value) or None
    return None


def parse_rss_feed(content: bytes, default_source: str | None = None) -> list[Article]:
    parsed = feedparser.parse(content)
    if parsed.bozo and not parsed.entries:
        raise NewsProviderError("RSS response could not be parsed.")

    articles = []
    feed_title = parsed.feed.get("title") or default_source
    for entry in parsed.entries:
        title = normalize_text(entry.get("title"))
        if not title:
            continue

        source = entry.get("source")
        source_name = source.get("title") if isinstance(source, dict) else None
        company = entry.get("company") or entry.get("company_name")
        date_value = entry.get("published_parsed") or entry.get("updated_parsed")
        if date_value is None:
            date_value = entry.get("published") or entry.get("updated")

        articles.append(
            Article(
                title=title,
                content=_description(entry),
                source=source_name or feed_title,
                provider="rss",
                company=normalize_text(company) if isinstance(company, str) else None,
                published_at=_parse_datetime(date_value),
                url=entry.get("link") or None,
            )
        )
    return articles


def _newsapi_articles(api_key: str) -> list[Article]:
    response = httpx.get(
        NEWS_API_URL,
        params={"q": "finance OR stocks OR markets", "sortBy": "publishedAt", "pageSize": 50},
        headers={"X-Api-Key": api_key},
        timeout=REQUEST_TIMEOUT,
        follow_redirects=True,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if response.is_error:
        code = payload.get("code") if isinstance(payload, dict) else None
        message = payload.get("message") if isinstance(payload, dict) else None
        detail = f" ({code})" if isinstance(code, str) and code else ""
        if isinstance(message, str) and message.strip():
            # A provider error should never echo a credential into the UI/logs.
            safe_message = message.replace(api_key, "[redacted]")
            detail += f": {safe_message}"
        raise NewsProviderError(f"HTTP {response.status_code}{detail}.")
    if not isinstance(payload, dict):
        raise NewsProviderError("NewsAPI returned an invalid JSON response.")
    if not isinstance(payload, dict) or payload.get("status") != "ok":
        raise NewsProviderError("NewsAPI did not return an OK status.")

    response_articles = payload.get("articles")
    if not isinstance(response_articles, list):
        raise NewsProviderError("NewsAPI returned an invalid articles list.")

    articles = []
    for item in response_articles:
        if not isinstance(item, dict):
            continue
        title = normalize_text(item.get("title"))
        if not title:
            continue
        source = item.get("source")
        company = item.get("company")
        articles.append(
            Article(
                title=title,
                content=normalize_text(item.get("description")) or None,
                source=source.get("name") if isinstance(source, dict) else None,
                provider="newsapi",
                company=normalize_text(company) if isinstance(company, str) else None,
                published_at=_parse_datetime(item.get("publishedAt")),
                url=item.get("url") or None,
            )
        )
    return articles


def deduplicate_articles(articles: Sequence[Article]) -> list[Article]:
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique = []
    for article in articles:
        title_key = normalize_text(article.title).casefold()
        if not title_key:
            continue
        if article.url:
            parsed = urlsplit(article.url)
            url_key = urlunsplit(
                (
                    parsed.scheme.lower(),
                    parsed.netloc.lower(),
                    parsed.path.rstrip("/"),
                    parsed.query,
                    "",
                )
            )
            if url_key in seen_urls:
                continue
            seen_urls.add(url_key)
        if title_key in seen_titles:
            continue
        seen_titles.add(title_key)
        unique.append(article)
    return unique


def _fetch_rss(feeds: Sequence[str]) -> tuple[list[Article], list[str]]:
    articles = []
    errors = []
    for index, feed_url in enumerate(feeds, start=1):
        try:
            response = httpx.get(
                feed_url,
                headers={"User-Agent": "FinancialNewsTracker/1.0"},
                timeout=REQUEST_TIMEOUT,
                follow_redirects=True,
            )
            response.raise_for_status()
            articles.extend(
                parse_rss_feed(
                    response.content,
                    default_source=urlsplit(feed_url).netloc or f"RSS feed {index}",
                )
            )
        except httpx.HTTPStatusError as exc:
            errors.append(f"RSS feed {index} returned HTTP {exc.response.status_code}.")
        except httpx.TimeoutException:
            errors.append(f"RSS feed {index} timed out after {REQUEST_TIMEOUT_SECONDS} seconds.")
        except (httpx.HTTPError, NewsProviderError, ValueError) as exc:
            errors.append(f"RSS feed {index} failed ({type(exc).__name__}).")
    return articles, errors


def fetch_news(
    provider: str | None = None,
    rss_feeds: Sequence[str] | None = None,
    api_key: str | None = None,
) -> NewsFetchResult:
    load_dotenv(ROOT / ".env")
    selected_provider = (provider or os.getenv("NEWS_PROVIDER", "rss")).strip().lower()
    feeds = list(rss_feeds) if rss_feeds is not None else _configured_feeds()
    key = api_key if api_key is not None else os.getenv("NEWS_API_KEY", "")
    errors: list[str] = []
    articles: list[Article] = []
    result_provider = selected_provider

    if selected_provider == "newsapi":
        if not key:
            errors.append("NEWS_API_KEY is missing; trying the configured RSS feeds.")
        else:
            try:
                articles = _newsapi_articles(key)
            except httpx.HTTPStatusError as exc:
                errors.append(f"NewsAPI returned HTTP {exc.response.status_code}; trying RSS feeds.")
            except httpx.TimeoutException:
                errors.append(f"NewsAPI timed out after {REQUEST_TIMEOUT_SECONDS} seconds; trying RSS feeds.")
            except httpx.ConnectError:
                errors.append(
                    "NewsAPI failed before receiving an HTTP response (connection error). "
                    "Check network access, "
                    "DNS, firewall, or proxy settings for newsapi.org; trying RSS feeds."
                )
            except (httpx.HTTPError, NewsProviderError, ValueError) as exc:
                errors.append(f"NewsAPI failed: {exc}; trying RSS feeds.")
        if not articles:
            if not feeds:
                errors.append("No RSS feeds are configured for fallback.")
            else:
                result_provider = "rss fallback"
                if not errors:
                    errors.append("NewsAPI returned no articles; showing RSS fallback results.")
                rss_articles, rss_errors = _fetch_rss(feeds)
                articles.extend(rss_articles)
                errors.extend(rss_errors)
    elif selected_provider == "rss":
        if not feeds:
            errors.append("No RSS feeds are configured. Set RSS_FEEDS in .env.")
        else:
            articles, errors = _fetch_rss(feeds)
    else:
        errors.append("NEWS_PROVIDER must be 'rss' or 'newsapi'; trying RSS feeds.")
        if feeds:
            result_provider = "rss fallback"
            articles, rss_errors = _fetch_rss(feeds)
            errors.extend(rss_errors)

    return NewsFetchResult(
        articles=deduplicate_articles(articles),
        errors=errors,
        provider=result_provider,
    )
