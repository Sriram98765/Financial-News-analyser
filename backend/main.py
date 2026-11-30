import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from backend.api.articles import router as articles_router
from backend.api.routes.health import router as health_router
from backend.api.routes.news import router as news_router
from backend.api.routes.sentiment import router as sentiment_router
from backend.api.routes.csv_analysis import router as csv_router
from backend.api.routes.stocks import router as stocks_router
from backend.api.routes.models import router as models_router
from backend.api.routes.settings import router as settings_router

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

app = FastAPI(title="FinPulse Financial News Intelligence")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        os.getenv("FRONTEND_ORIGIN", ""),
    ],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(news_router)
app.include_router(sentiment_router)
app.include_router(csv_router)
app.include_router(stocks_router)
app.include_router(models_router)
app.include_router(settings_router)
app.include_router(articles_router)
