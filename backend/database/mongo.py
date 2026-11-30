"""Optional MongoDB persistence for fetched article analysis and refresh history."""

import hashlib
import os
from datetime import datetime, timezone
from typing import Sequence
from urllib.parse import urlsplit, urlunsplit

from backend.models.article import Article


class MongoPersistenceError(RuntimeError):
    """Raised when configured MongoDB persistence is unavailable."""


def _article_id(article: Article) -> str:
    if article.url:
        parsed = urlsplit(article.url.strip())
        canonical = urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path.rstrip("/"), parsed.query, ""))
        identity = f"url:{canonical}"
    else:
        published = article.published_at.isoformat() if article.published_at else ""
        identity = f"title:{article.title.strip().casefold()}|source:{(article.source or '').strip().casefold()}|published:{published}"
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


class MongoNewsStore:
    """Small persistence adapter; callers decide whether storage is enabled."""

    def __init__(self, uri: str, database: str, articles_collection: str, refresh_collection: str):
        try:
            from pymongo import MongoClient

            self.client = MongoClient(
                uri,
                serverSelectionTimeoutMS=2500,
                connectTimeoutMS=2500,
            )
            self.client.admin.command("ping")
            db = self.client[database]
            self.articles = db[articles_collection]
            self.refreshes = db[refresh_collection]
            self.refreshes.create_index("fetched_at")
        except ImportError as exc:
            raise MongoPersistenceError("MongoDB persistence requires pymongo.") from exc
        except Exception as exc:
            raise MongoPersistenceError(f"MongoDB is unavailable ({type(exc).__name__}).") from exc

    def save_refresh(self, provider: str, fetched_at: datetime, article_count: int, errors: Sequence[str]) -> None:
        try:
            self.refreshes.insert_one({
                "provider": provider,
                "fetched_at": fetched_at,
                "article_count": int(article_count),
                "errors": list(errors),
            })
        except Exception as exc:
            raise MongoPersistenceError(f"Refresh history could not be saved ({type(exc).__name__}).") from exc

    def upsert_articles(
        self,
        articles: Sequence[Article],
        sentiments: Sequence[str],
        scores: Sequence[float],
        entities: Sequence[dict],
        provider: str,
        analyzed_at: datetime | None = None,
        sentiment_model: str = "FinBERT",
        predicted_at: datetime | None = None,
        ticker_mappings: dict[str, str] | None = None,
    ) -> int:
        if not (len(articles) == len(sentiments) == len(scores) == len(entities)):
            raise ValueError("Article, sentiment, score, and entity batches must have equal lengths.")
        if not articles:
            return 0

        from pymongo import UpdateOne

        now = analyzed_at or datetime.now(timezone.utc)
        operations = []
        for index, (article, sentiment, score, entity_data) in enumerate(zip(articles, sentiments, scores, entities)):
            fields = {
                "title": article.title,
                "content": article.content,
                "source": article.source,
                "article_provider": article.provider or provider,
                "company": article.company,
                "published_at": article.published_at,
                "url": article.url,
                "sentiment": sentiment,
                "sentiment_score": float(score),
                "sentiment_score_calibrated": False,
                "sentiment_model": sentiment_model,
                "prediction_timestamp": predicted_at or now,
                "entities": entity_data.get("entities", []),
                "provider": article.provider or provider,
                "last_seen_at": now,
                "analyzed_at": now,
            }
            confirmed_names = [article.company or ""]
            confirmed_names.extend(
                entity.get("text", "")
                for entity in entity_data.get("entities", [])
                if entity.get("label") == "ORG"
            )
            for name in confirmed_names:
                if ticker_mappings and name.casefold() in ticker_mappings:
                    fields["confirmed_ticker"] = ticker_mappings[name.casefold()]
                    break
            operations.append(UpdateOne(
                {"_id": _article_id(article)},
                {
                    "$set": fields,
                    "$setOnInsert": {"first_seen_at": now},
                },
                upsert=True,
            ))
        try:
            self.articles.bulk_write(operations, ordered=False)
        except Exception as exc:
            raise MongoPersistenceError(f"Article analysis could not be saved ({type(exc).__name__}).") from exc
        return len(operations)

    def close(self) -> None:
        self.client.close()


def mongo_settings_from_env() -> dict[str, str] | None:
    """Return non-secret collection settings only when a URI is configured."""
    uri = os.getenv("MONGODB_URI", "").strip()
    if not uri:
        return None
    return {
        "uri": uri,
        "database": os.getenv("MONGODB_DATABASE", "financial_news").strip() or "financial_news",
        "articles_collection": os.getenv("MONGODB_ARTICLES_COLLECTION", "articles").strip() or "articles",
        "refresh_collection": os.getenv("MONGODB_REFRESH_COLLECTION", "refresh_history").strip() or "refresh_history",
    }
