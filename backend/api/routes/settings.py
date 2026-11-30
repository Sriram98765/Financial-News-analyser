import os

from fastapi import APIRouter

from backend.database.mongo import mongo_settings_from_env

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def settings():
    mongo = mongo_settings_from_env()
    return {
        "news_provider": os.getenv("NEWS_PROVIDER", "rss"),
        "rss_configured": bool(os.getenv("RSS_FEEDS", "").strip()),
        "newsapi_configured": bool(os.getenv("NEWS_API_KEY", "").strip()),
        "mongodb_configured": mongo is not None,
        "mongodb_database": mongo["database"] if mongo else None,
    }
