"""Financial newsroom aggregation, source metadata, caching, and FinBERT jobs."""
import hashlib
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv

from backend.models.article import Article
from backend.nlp.finbert import FinBERTError, load_finbert_model, predict_finbert_predictions
from backend.services import news as news_service

NEWS_CATEGORIES = {
    "Top Financial News": (),
    "Stock Market": ("stock", "stocks", "shares", "equity", "market", "nasdaq", "dow jones", "s&p 500", "sensex", "nifty"),
    "Global Economy": ("economy", "economic", "inflation", "gdp", "interest rate", "central bank", "federal reserve", "ecb", "growth", "recession"),
    "Corporate Earnings": ("earnings", "quarterly results", "revenue", "profit", "loss", "guidance", "fiscal quarter"),
    "Mergers & Acquisitions": ("merger", "acquisition", "takeover", "buyout", "deal", "acquires", "acquired"),
    "Technology Companies": ("technology", "tech company", "artificial intelligence", "chipmaker", "semiconductor", "software", "apple", "microsoft", "nvidia", "google", "amazon", "meta", "tesla"),
    "Banking & Finance": ("bank", "banking", "lender", "finance", "financial services", "credit", "loan", "rbi", "fed"),
    "Cryptocurrency": ("crypto", "cryptocurrency", "bitcoin", "ethereum", "blockchain", "digital asset"),
    "Indian Markets": ("india", "indian market", "nse", "bse", "sensex", "nifty", "rupee", "rbi", "reliance", "tata consultancy", "infosys"),
    "US Markets": ("u.s. market", "us market", "wall street", "nasdaq", "nyse", "s&p 500", "dow jones", "federal reserve", "sec filing"),
}

FINANCIAL_TERMS = tuple(sorted({
    "stock", "stocks", "share", "shares", "market", "markets", "equity", "earnings", "revenue", "profit", "loss",
    "inflation", "gdp", "economy", "economic", "bank", "banking", "finance", "financial", "investor", "investors",
    "bond", "bonds", "fund", "funds", "rates", "interest rate", "central bank", "merger", "acquisition", "ipo",
    "nasdaq", "nyse", "nse", "bse", "sensex", "nifty", "dow jones", "s&p 500", "cryptocurrency", "bitcoin", "oil prices",
    "commodities", "trading", "dividend", "valuation", "rupee", "dollar", "treasury", "regulator", "sec filing",
    "apple", "microsoft", "nvidia", "tesla", "amazon", "google", "meta", "reliance", "infosys", "tata consultancy",
}))

KNOWN_COMPANIES = (
    "Apple", "Microsoft", "NVIDIA", "Tesla", "Amazon", "Alphabet", "Google", "Meta", "Berkshire Hathaway",
    "JPMorgan", "Bank of America", "Goldman Sachs", "Reliance Industries", "Tata Consultancy Services", "Infosys", "HDFC Bank",
)

_lock = threading.RLock()
_sentiment_lock = threading.RLock()
_store: dict[str, Any] = {
    "articles": [], "provider_status": [], "errors": [], "fetched_at": None,
    "refresh_status": "idle", "sentiment_status": "idle", "sentiment_error": None,
}
_sentiment_cache: dict[str, dict[str, Any]] = {}
_finbert_model = None


def _feed_urls(env_name: str) -> list[str]:
    value = os.getenv(env_name, "")
    return [item.strip() for item in re.split(r"[,;\n]", value) if item.strip()]


def _configured_secret(name: str) -> str:
    value = os.getenv(name, "").strip()
    return "" if value.casefold().startswith(("your_", "replace_me", "changeme")) else value


def _is_financial(article: Article) -> bool:
    text = f"{article.title} {article.content or ''}".casefold()
    return any(re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) for term in FINANCIAL_TERMS)


def _article_categories(article: Article) -> list[str]:
    text = f"{article.title} {article.content or ''}".casefold()
    found = [category for category, terms in NEWS_CATEGORIES.items()
             if category != "Top Financial News" and any(re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) for term in terms)]
    return ["Top Financial News", *found] if _is_financial(article) else found


def _related_companies(article: Article) -> list[str]:
    text = f"{article.title} {article.content or ''}".casefold()
    return [name for name in KNOWN_COMPANIES if re.search(r"(?<![a-z0-9])" + re.escape(name.casefold()) + r"(?![a-z0-9])", text)]


def canonical_article_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
             if not key.casefold().startswith("utm_") and key.casefold() not in {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source"}]
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), urlencode(query), ""))


def _title_similarity(left: str, right: str) -> float:
    a = re.sub(r"[^a-z0-9 ]", " ", left.casefold())
    b = re.sub(r"[^a-z0-9 ]", " ", right.casefold())
    if len(a) < 28 or len(b) < 28:
        return 0.0
    ratio = SequenceMatcher(None, a, b).ratio()
    at, bt = set(a.split()), set(b.split())
    overlap = len(at & bt) / max(1, len(at | bt))
    return max(ratio, overlap)


def _timestamp_value(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _priority(article: Article, coverage_count: int) -> float:
    now = datetime.now(timezone.utc)
    published = article.published_at
    recency = 0.0
    if published:
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        hours = max(0.0, (now - published.astimezone(timezone.utc)).total_seconds() / 3600)
        recency = max(0.0, 4.0 * (1.0 - min(hours, 168.0) / 168.0))
    terms = sum(1 for term in FINANCIAL_TERMS if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", f"{article.title} {article.content or ''}".casefold()))
    source_bonus = 0.5 if article.source and article.url else 0.0
    return round(recency + min(terms, 5) * 0.25 + source_bonus, 3)


def _base_record(article: Article) -> dict[str, Any]:
    return article.model_dump(mode="json")


def _group_articles(articles: list[Article]) -> list[dict[str, Any]]:
    groups: list[list[Article]] = []
    url_groups: dict[str, int] = {}
    for article in articles:
        canonical = canonical_article_url(article.url)
        matched_index = url_groups.get(canonical) if canonical else None
        if matched_index is None:
            for index, group in enumerate(groups):
                if _title_similarity(article.title, group[0].title) >= 0.91:
                    matched_index = index
                    break
        if matched_index is None:
            matched_index = len(groups)
            groups.append([article])
        else:
            groups[matched_index].append(article)
        if canonical:
            url_groups[canonical] = matched_index

    records = []
    for group in groups:
        best = max(group, key=lambda item: (bool(item.full_content), len(item.full_content or ""), len(item.content or ""), bool(item.author), bool(item.url)))
        source_links = []
        seen = set()
        for item in group:
            link = canonical_article_url(item.url)
            identity = (item.source or item.provider or "Unknown", link, item.provider or "unknown")
            if link and identity not in seen:
                seen.add(identity)
                source_links.append({"source": item.source or item.provider or "Unknown", "provider": item.provider or "unknown", "url": item.url})
        article_id = hashlib.sha256((canonical_article_url(best.url) or best.title.casefold()).encode("utf-8")).hexdigest()[:24]
        record = _base_record(best)
        record.update({
            "article_id": article_id,
            "canonical_url": canonical_article_url(best.url),
            "categories": _article_categories(best),
            "related_companies": _related_companies(best),
            "related_coverage": source_links,
            "coverage_count": len({source for source, _, _ in seen}),
            "duplicate_count": max(0, len(group) - 1),
            "sentiment": None,
            "sentiment_score": None,
            "sentiment_status": "pending",
            "priority_score": 0.0,
            "full_content_available": bool(best.full_content),
        })
        record["priority_score"] = _priority(best, record["coverage_count"])
        records.append(record)
    return sorted(records, key=lambda row: (row["priority_score"], row.get("published_at") or ""), reverse=True)


def _fetch_rss_group(urls: list[str], provider: str, source_label: str) -> tuple[list[Article], dict[str, Any], list[str]]:
    if not urls:
        return [], {"source": source_label, "status": "not_configured", "fetched_count": 0, "unique_count": 0}, []
    articles, errors = news_service._fetch_rss(urls)
    for article in articles:
        article.provider = provider
    relevant = [article for article in articles if _is_financial(article)]
    status = "ok" if not errors else ("partial" if articles else "error")
    return relevant, {"source": source_label, "status": status, "fetched_count": len(articles), "unique_count": len(relevant)}, errors


def fetch_all_sources() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Fetch each configured source independently; isolate every provider error."""
    load_dotenv(news_service.ROOT / ".env")
    now = date.today()
    start = now - timedelta(days=14)
    news_key = _configured_secret("NEWS_API_KEY")
    query_terms = ("finance OR stocks OR markets OR earnings")

    providers: dict[str, Any] = {}
    if news_key:
        def fetch_newsapi():
            return news_service._newsapi_articles(news_key, query_terms, start, now)
        providers["NewsAPI"] = fetch_newsapi
    else:
        providers["NewsAPI"] = None
    newsdata_key = _configured_secret("NEWSDATA_API_KEY")
    providers["NewsData.io"] = (lambda: news_service._newsdata_articles(newsdata_key, query_terms, start, now)) if newsdata_key else None
    providers["RSS"] = lambda: _fetch_rss_group(_feed_urls("RSS_FEEDS"), "rss", "Financial RSS")
    providers["Company IR"] = lambda: _fetch_rss_group(_feed_urls("IR_RSS_FEEDS"), "company_ir", "Company IR RSS")
    providers["Regulatory"] = lambda: _fetch_rss_group(_feed_urls("REGULATORY_RSS_FEEDS"), "regulatory", "Regulatory RSS")

    articles: list[Article] = []
    statuses: list[dict[str, Any]] = []
    errors: list[str] = []
    def run(name, function):
        if function is None:
            return name, [], {"source": name, "status": "not_configured", "fetched_count": 0, "unique_count": 0}, []
        try:
            result = function()
            if name in {"RSS", "Company IR", "Regulatory"}:
                batch, status, provider_errors = result
            else:
                batch = result
                status = {"source": name, "status": "ok", "fetched_count": len(batch), "unique_count": len(batch)}
                provider_errors = []
            return name, batch, status, provider_errors
        except Exception as exc:
            return name, [], {"source": name, "status": "error", "fetched_count": 0, "unique_count": 0}, [f"{name} failed ({type(exc).__name__}): {str(exc)}"]

    with ThreadPoolExecutor(max_workers=5, thread_name_prefix="finpulse-news") as executor:
        futures = [executor.submit(run, name, function) for name, function in providers.items()]
        for future in as_completed(futures):
            name, batch, status, provider_errors = future.result()
            articles.extend(batch)
            statuses.append(status)
            errors.extend(provider_errors)

    relevant = [article for article in articles if _is_financial(article)]
    grouped = _group_articles(relevant)
    provider_aliases = {"NewsAPI": "newsapi", "NewsData.io": "newsdata", "RSS": "rss", "Financial RSS": "rss", "Company IR": "company_ir", "Company IR RSS": "company_ir", "Regulatory": "regulatory", "Regulatory RSS": "regulatory"}
    for status in statuses:
        provider_id = provider_aliases[status["source"]]
        status["unique_count"] = sum(1 for row in grouped if any(link.get("provider") == provider_id for link in row["related_coverage"]))
    return grouped, sorted(statuses, key=lambda item: item["source"]), errors


def start_refresh() -> bool:
    with _lock:
        if _store["refresh_status"] in {"fetching", "analyzing"}:
            return False
        _store["refresh_status"] = "fetching"
        _store["sentiment_status"] = "pending"
        _store["sentiment_error"] = None
        return True


def run_refresh_job() -> None:
    global _finbert_model
    try:
        articles, statuses, errors = fetch_all_sources()
        with _lock:
            _store.update({"articles": articles, "provider_status": statuses, "errors": errors,
                           "fetched_at": datetime.now(timezone.utc), "refresh_status": "complete",
                           "sentiment_status": "pending" if articles else "complete", "sentiment_error": None})
        if articles:
            analyze_pending_sentiment()
    except Exception as exc:
        with _lock:
            _store["refresh_status"] = "error"
            _store["errors"] = [f"News refresh failed ({type(exc).__name__})."]
            _store["sentiment_status"] = "unavailable"


def analyze_pending_sentiment() -> None:
    global _finbert_model
    with _lock:
        articles = list(_store["articles"])
        _store["sentiment_status"] = "analyzing"
    try:
        if _finbert_model is None:
            _finbert_model = load_finbert_model()
        for offset in range(0, len(articles), 16):
            batch = articles[offset:offset + 16]
            keys = [hashlib.sha256(f"{item['title']}\n{item.get('content') or ''}".casefold().encode()).hexdigest() for item in batch]
            missing = [index for index, key in enumerate(keys) if key not in _sentiment_cache]
            if missing:
                try:
                    texts = [f"{batch[index]['title']}. {batch[index].get('content') or ''}"[:4000] for index in missing]
                    predictions = predict_finbert_predictions(_finbert_model, texts)
                    with _sentiment_lock:
                        for index, prediction in zip(missing, predictions):
                            _sentiment_cache[keys[index]] = prediction
                except (FinBERTError, OSError, ValueError) as exc:
                    for index in missing:
                        batch[index]["sentiment_status"] = "unavailable"
                        batch[index]["sentiment_error"] = f"FinBERT unavailable ({type(exc).__name__})."
            for index, item in enumerate(batch):
                prediction = _sentiment_cache.get(keys[index])
                if prediction:
                    item["sentiment"] = prediction["label"]
                    item["sentiment_score"] = prediction["score"]
                    item["sentiment_status"] = "complete"
        with _lock:
            _store["articles"] = articles
            unavailable = any(item.get("sentiment_status") == "unavailable" for item in articles)
            _store["sentiment_status"] = "partial" if unavailable else "complete"
            if unavailable:
                _store["sentiment_error"] = "Some articles are available without sentiment because FinBERT inference failed."
    except (FinBERTError, OSError, ValueError) as exc:
        with _lock:
            for item in _store["articles"]:
                item["sentiment_status"] = "unavailable"
            _store["sentiment_status"] = "unavailable"
            _store["sentiment_error"] = f"FinBERT unavailable ({type(exc).__name__}); articles remain readable."


def refresh_status() -> dict[str, Any]:
    with _lock:
        return {key: _store[key] for key in ("refresh_status", "sentiment_status", "sentiment_error", "fetched_at", "errors", "provider_status")}


def feed_page(*, category=None, source=None, sentiment=None, query=None, date_from=None, date_to=None,
              sort="relevance", page=1, page_size=20) -> dict[str, Any]:
    with _lock:
        records = list(_store["articles"])
        metadata = {key: _store[key] for key in ("provider_status", "errors", "fetched_at", "refresh_status", "sentiment_status", "sentiment_error")}
    filtered = records
    if category:
        filtered = [row for row in filtered if category.casefold() in [item.casefold() for item in row["categories"]]]
    if source:
        filtered = [row for row in filtered if source.casefold() in (row.get("source") or "").casefold() or source.casefold() == (row.get("provider") or "").casefold()]
    if sentiment and sentiment.casefold() != "all":
        filtered = [row for row in filtered if row.get("sentiment") == sentiment.casefold()]
    if query:
        term = query.strip().casefold()
        filtered = [row for row in filtered if term in " ".join((row.get("title") or "", row.get("content") or "", " ".join(row.get("related_companies") or []))).casefold()]
    if date_from:
        filtered = [row for row in filtered if row.get("published_at") and row["published_at"][:10] >= date_from.isoformat()]
    if date_to:
        filtered = [row for row in filtered if row.get("published_at") and row["published_at"][:10] <= date_to.isoformat()]
    if sort == "newest":
        filtered.sort(key=lambda row: row.get("published_at") or "", reverse=True)
    else:
        filtered.sort(key=lambda row: (row.get("priority_score", 0), row.get("published_at") or ""), reverse=True)
    total = len(filtered)
    start = (page - 1) * page_size
    return {"items": filtered[start:start + page_size], "page": page, "page_size": page_size, "total": total, **metadata}


def available_categories() -> list[dict[str, Any]]:
    with _lock:
        records = list(_store["articles"])
    counts: dict[str, int] = {}
    for row in records:
        for category in row.get("categories", []):
            counts[category] = counts.get(category, 0) + 1
    return [{"name": name, "count": counts[name]} for name in NEWS_CATEGORIES if counts.get(name)]


def available_sources() -> list[dict[str, Any]]:
    with _lock:
        records = list(_store["articles"])
        statuses = list(_store["provider_status"])
    publishers = {}
    for row in records:
        name = row.get("source") or row.get("provider") or "Unknown"
        publishers[name] = publishers.get(name, 0) + 1
    return {"publishers": [{"name": name, "article_count": count} for name, count in sorted(publishers.items())],
            "providers": statuses}


def article_detail(article_id: str) -> dict[str, Any] | None:
    with _lock:
        records = list(_store["articles"])
    item = next((row for row in records if row["article_id"] == article_id), None)
    if item is None:
        return None
    categories = set(item.get("categories", [])) - {"Top Financial News"}
    related = [row for row in records if row["article_id"] != article_id and
               (set(row.get("related_companies", [])) & set(item.get("related_companies", [])) or
                (set(row.get("categories", [])) - {"Top Financial News"}) & categories)][:5]
    return {**item, "reading_content": item.get("full_content") or item.get("content"),
            "content_status": "full_content_available" if item.get("full_content_available") else "summary_only",
            "content_notice": None if item.get("full_content_available") else "The source provided a summary only. Read the full article on the publisher's website.",
            "related_articles": related}


def category_labels() -> list[str]:
    return list(NEWS_CATEGORIES)
