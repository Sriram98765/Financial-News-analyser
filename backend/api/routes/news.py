import os
from fastapi import APIRouter, Body, HTTPException

from backend.services.news import fetch_news

router = APIRouter(prefix="/api/news", tags=["news"])


@router.post("/fetch")
def fetch(provider: str | None = Body(default=None, embed=True)):
    try:
        result = fetch_news(provider=provider)
        return {
            "articles": [article.model_dump(mode="json") for article in result.articles],
            "errors": result.errors,
            "provider": result.provider,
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
    }
