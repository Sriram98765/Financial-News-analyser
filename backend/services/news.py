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
NEWSDATA_API_URL = "https://newsdata.io/api/1/news"
REQUEST_TIMEOUT_SECONDS = 12
REQUEST_TIMEOUT = httpx.Timeout(REQUEST_TIMEOUT_SECONDS, connect=5.0)
_NEWSDATA_HEALTH: dict[str, Any] = {
    "configured": False, "status": "not_configured", "http_status": None,
    "endpoint": NEWSDATA_API_URL, "last_successful_fetch": None,
    "last_attempt": None, "message": None,
}


@dataclass
class NewsFetchResult:
    articles: list[Article]
    errors: list[str]
    provider: str
    sources: list[dict[str, Any]] | None = None


class NewsProviderError(ValueError):
    pass


def _sanitize_provider_body(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            for key in ("apikey", "api_key", "access_key"):
                payload.pop(key, None)
        text = str(payload)
    except ValueError:
        text = response.text
    return re.sub(r"(?i)(api[-_ ]?key|access[-_ ]?key)\s*[:=]\s*[^,;\s}]+", r"\1=[redacted]", text)[:500]


def newsdata_health() -> dict[str, Any]:
    return dict(_NEWSDATA_HEALTH)


def _configured_feeds() -> list[str]:
    configured = os.getenv("RSS_FEEDS", "")
    return [feed.strip() for feed in re.split(r"[,;\n]", configured) if feed.strip()]


def _configured_key(name: str) -> str:
    value = os.getenv(name, "").strip()
    return "" if value.casefold().startswith(("your_", "replace_me", "changeme")) else value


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


def _full_content(entry: dict[str, Any]) -> str | None:
    """Return publisher-supplied full feed content only; never scrape the URL."""
    content = entry.get("content")
    if isinstance(content, list):
        values = [normalize_text(item.get("value")) for item in content if isinstance(item, dict)]
        value = "\n\n".join(item for item in values if item)
        return value or None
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
                full_content=_full_content(entry),
                author=normalize_text(entry.get("author")) or None,
                source=source_name or feed_title,
                provider="rss",
                company=normalize_text(company) if isinstance(company, str) else None,
                published_at=_parse_datetime(date_value),
                url=entry.get("link") or None,
            )
        )
    return articles


def _newsapi_articles(api_key: str, query: str = "finance OR stocks OR markets", start=None, end=None) -> list[Article]:
    params = {"q": query, "sortBy": "publishedAt", "pageSize": 100, "language": "en"}
    if start:
        params["from"] = start.isoformat()
    if end:
        params["to"] = end.isoformat()
    response = httpx.get(
        NEWS_API_URL,
        params=params,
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
                author=normalize_text(item.get("author")) or None,
                source=source.get("name") if isinstance(source, dict) else None,
                provider="newsapi",
                company=normalize_text(company) if isinstance(company, str) else None,
                published_at=_parse_datetime(item.get("publishedAt")),
                url=item.get("url") or None,
            )
        )
    return articles


def _newsdata_articles(api_key: str, query: str = "finance OR stocks OR markets OR earnings", start=None, end=None) -> list[Article]:
    params = {"q": query, "language": "en", "size": 10}
    # if start:
    #     params["from_date"] = start.isoformat()
    # if end:
    #     params["to_date"] = end.isoformat()
    _NEWSDATA_HEALTH.update({"configured": bool(api_key), "status": "checking", "last_attempt": datetime.now(timezone.utc).isoformat(), "endpoint": NEWSDATA_API_URL})
    response = None
    last_error = None
    for attempt in range(3):
        try:
            response = httpx.get(NEWSDATA_API_URL, params=params,
                                 headers={"X-ACCESS-KEY": api_key, "User-Agent": "FinPulse/1.0 (financial research)"},
                                 timeout=REQUEST_TIMEOUT, follow_redirects=True)
            if response.status_code not in {429, 500, 502, 503, 504} or attempt == 2:
                break
            retry_after = response.headers.get("Retry-After")
            try:
                delay = min(8.0, max(0.5, float(retry_after))) if retry_after else 2 ** attempt
            except ValueError:
                delay = 2 ** attempt
            time.sleep(delay)
        except httpx.HTTPError as exc:
            last_error = exc
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    if response is None:
        raise last_error or NewsProviderError("NewsData.io did not return a response.")
    status_code = response.status_code
    body = _sanitize_provider_body(response)
    _NEWSDATA_HEALTH.update({"http_status": status_code, "message": body})
    if status_code == 400:
        _NEWSDATA_HEALTH["status"] = "invalid_parameters"
        raise NewsProviderError(f"NewsData.io HTTP 400: invalid parameters ({body}).")
    if status_code in {401, 403}:
        _NEWSDATA_HEALTH["status"] = "authentication_error"
        raise NewsProviderError(f"NewsData.io HTTP {status_code}: authentication or access issue ({body}).")
    if status_code == 429:
        _NEWSDATA_HEALTH["status"] = "rate_limited"
        raise NewsProviderError(f"NewsData.io HTTP 429: rate limit or quota exceeded ({body}).")
    if status_code >= 500:
        _NEWSDATA_HEALTH["status"] = "provider_error"
        raise NewsProviderError(f"NewsData.io HTTP {status_code}: provider error ({body}).")
    response.raise_for_status()
    
    try:
        payload = response.json()
    except ValueError as exc:
        raise NewsProviderError("NewsData.io returned invalid JSON.") from exc
    if not isinstance(payload, dict) or payload.get("status") == "error":
        message = payload.get("results", {}).get("message") if isinstance(payload, dict) and isinstance(payload.get("results"), dict) else None
        _NEWSDATA_HEALTH["status"] = "provider_rejected"
        raise NewsProviderError(f"NewsData.io rejected the request{': ' + str(message) if message else ''} ({body}).")
    if not isinstance(payload.get("results", []), list):
        raise NewsProviderError("NewsData.io returned an invalid results list.")
    _NEWSDATA_HEALTH.update({"status": "ok", "message": None, "last_successful_fetch": datetime.now(timezone.utc).isoformat()})
    articles = []
    for item in payload.get("results", []):
        if not isinstance(item, dict):
            continue
        title = normalize_text(item.get("title"))
        url = item.get("link")
        if not title or not isinstance(url, str) or not url.startswith(("http://", "https://")):
            continue
        articles.append(Article(
            title=title,
            content=normalize_text(item.get("description")) or None,
            author=normalize_text(", ".join(item.get("creator") or [])) or None,
            source=normalize_text(item.get("source_name") or item.get("source_id")) or None,
            provider="newsdata",
            published_at=_parse_datetime(item.get("pubDate")),
            url=url,
        ))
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
        except Exception as exc:
            errors.append(f"RSS feed {index} failed ({type(exc).__name__}).")
    return articles, errors


def fetch_news(
    provider: str | None = None,
    rss_feeds: Sequence[str] | None = None,
    api_key: str | None = None,
    query: str | None = None,
) -> NewsFetchResult:
    load_dotenv(ROOT / ".env")
    selected_provider = (provider or os.getenv("NEWS_PROVIDER", "rss")).strip().lower()
    feeds = list(rss_feeds) if rss_feeds is not None else _configured_feeds()
    explicitly_empty_feeds = rss_feeds is not None and not feeds
    key = api_key if api_key is not None else _configured_key("NEWS_API_KEY")
    errors: list[str] = []
    articles: list[Article] = []
    result_provider = selected_provider
    source_status: list[dict[str, Any]] = []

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
            rss_articles, rss_errors = _fetch_rss(feeds)
            articles.extend(rss_articles)
            errors.extend(rss_errors)
    else:
        errors.append("NEWS_PROVIDER must be 'rss' or 'newsapi'; trying RSS feeds.")
        if feeds:
            result_provider = "rss fallback"
            articles, rss_errors = _fetch_rss(feeds)
            errors.extend(rss_errors)

    newsdata_key = _configured_key("NEWSDATA_API_KEY")
    if explicitly_empty_feeds:
        source_status.append({"source": "NewsData.io", "status": "skipped", "article_count": 0})
    elif newsdata_key:
        try:
            found = _newsdata_articles(newsdata_key, query or "finance OR stocks OR markets")
            articles.extend(found)
            source_status.append({"source": "NewsData.io", "status": "ok", "article_count": len(found)})
        except Exception as exc:
            errors.append(f"NewsData.io failed ({type(exc).__name__}): {str(exc)}")
            source_status.append({"source": "NewsData.io", "status": "error", "article_count": 0})
    else:
        source_status.append({"source": "NewsData.io", "status": "not_configured", "article_count": 0})

    source_status.extend([
        {"source": "RSS", "status": "ok" if any(a.provider == "rss" for a in articles) else "unavailable", "article_count": sum(a.provider == "rss" for a in articles)},
        {"source": "NewsAPI", "status": "ok" if any(a.provider == "newsapi" for a in articles) else ("configured" if key else "not_configured"), "article_count": sum(a.provider == "newsapi" for a in articles)},
    ])
    return NewsFetchResult(
        articles=deduplicate_articles(articles),
        errors=errors,
        provider=result_provider,
        sources=source_status,
    )


def company_relevance(article: Article, name: str, ticker: str, aliases: Sequence[str]) -> tuple[bool, str | None]:
    """Conservative textual relevance check; short ambiguous aliases need context."""
    text = f"{article.title} {article.content or ''}"
    for term in dict.fromkeys([name, *aliases, ticker]):
        if not term:
            continue
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", text, re.I):
            # Apple alone is ambiguous (fruit); require corporate/news context.
            if term.casefold() in {"apple", "ril"} and not re.search(
                r"\b(inc\.?|iphone|ipad|mac|ios|app store|tim cook|shares?|stock|earnings|revenue|company|ceo|nasdaq|reliance|industries)\b", text, re.I
            ):
                continue
            return True, f"Matched {term} in headline or description"
    if article.company and article.company.casefold() in {name.casefold(), *(a.casefold() for a in aliases)}:
        return True, "Provider company metadata matched"
    return False, None


def fetch_company_news(name: str, ticker: str, aliases: Sequence[str], start=None, end=None) -> tuple[list[Article], list[dict[str, Any]], list[str]]:
    """Fetch company scoped news from all configured/free sources independently."""
    load_dotenv(ROOT / ".env")
    terms = list(dict.fromkeys([name, *aliases, ticker]))
    query = " OR ".join(f'"{term}"' for term in terms if term)
    feeds = _configured_feeds()
    key = _configured_key("NEWS_API_KEY")
    collected: list[Article] = []
    statuses: list[dict[str, Any]] = []
    errors: list[str] = []

    if key:
        try:
            found = _newsapi_articles(key, query, start, end)
            collected.extend(found)
            statuses.append({"source": "NewsAPI", "status": "ok", "article_count": len(found)})
        except Exception as exc:
            statuses.append({"source": "NewsAPI", "status": "error", "article_count": 0})
            errors.append(f"NewsAPI unavailable ({type(exc).__name__}).")
    else:
        statuses.append({"source": "NewsAPI", "status": "not_configured", "article_count": 0})

    newsdata_key = _configured_key("NEWSDATA_API_KEY")
    if newsdata_key:
      try:
        found = _newsdata_articles(newsdata_key, query, start, end)
        collected.extend(found)
        statuses.append({"source": "NewsData.io", "status": "ok", "article_count": len(found)})
      except Exception as exc:
        statuses.append({"source": "NewsData.io", "status": "error", "article_count": 0})
        errors.append(f"NewsData.io unavailable ({type(exc).__name__}): {str(exc)}")
    else:
        statuses.append({"source": "NewsData.io", "status": "not_configured", "article_count": 0})

    if feeds:
        found, feed_errors = _fetch_rss(feeds)
        relevant = [a for a in found if company_relevance(a, name, ticker, aliases)[0]]
        collected.extend(relevant)
        statuses.append({"source": "RSS", "status": "ok" if not feed_errors else "partial", "article_count": len(relevant)})
        if feed_errors:
            errors.extend(feed_errors)
    else:
        statuses.append({"source": "RSS", "status": "not_configured", "article_count": 0})

    filtered = [a for a in collected if company_relevance(a, name, ticker, aliases)[0]]
    unique = deduplicate_articles(filtered)
    return unique, statuses, errors
