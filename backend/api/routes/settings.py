import os

from fastapi import APIRouter

from backend.database.mongo import mongo_settings_from_env

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _configured(name: str) -> bool:
    value = os.getenv(name, "").strip()
    return bool(value and not value.casefold().startswith(("your_", "replace_me", "changeme")))


@router.get("")
def settings():
    mongo = mongo_settings_from_env()
    return {
        "news_provider": os.getenv("NEWS_PROVIDER", "rss"),
        "rss_configured": _configured("RSS_FEEDS"),
        "newsapi_configured": _configured("NEWS_API_KEY"),
        "newsdata_configured": _configured("NEWSDATA_API_KEY"),
        "ir_rss_configured": _configured("IR_RSS_FEEDS"),
        "regulatory_rss_configured": _configured("REGULATORY_RSS_FEEDS"),
        "alpaca_configured": _configured("ALPACA_API_KEY") and _configured("ALPACA_SECRET_KEY"),
        "alpaca_feed": os.getenv("ALPACA_DATA_FEED", "iex").strip().lower(),
        "nse_bhavcopy_configured": bool(os.getenv("NSE_BHAVCOPY_MCP_URL", "").strip()),
        "nse_cm_configured": bool(os.getenv("NSE_CM_MCP_URL", "").strip()),
        "mongodb_configured": mongo is not None,
        "mongodb_database": mongo["database"] if mongo else None,
    }
