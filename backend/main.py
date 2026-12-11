import os
import secrets

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from backend.api.routes.health import router as health_router
from backend.api.routes.news import router as news_router, company_router
from backend.api.routes.newsroom import router as newsroom_router
from backend.api.routes.sentiment import router as sentiment_router
from backend.api.routes.stocks import router as stocks_router
from backend.api.routes.settings import router as settings_router
from backend.api.routes.auth import router as auth_router
from backend.api.routes.history import router as history_router
from backend.api.routes.chat import router as chat_router
from backend.api.routes.nlp import router as nlp_router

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
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def csrf_protection(request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.cookies.get("finpulse_access") and not request.url.path.startswith(("/api/auth/login", "/api/auth/register")):
        csrf_cookie = request.cookies.get("finpulse_csrf")
        csrf_header = request.headers.get("X-CSRF-Token")
        if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "CSRF validation failed."}, status_code=403)
    return await call_next(request)

app.include_router(health_router)
app.include_router(news_router)
app.include_router(company_router)
app.include_router(sentiment_router)
app.include_router(newsroom_router)
app.include_router(stocks_router)
app.include_router(settings_router)
app.include_router(auth_router)
app.include_router(history_router)
app.include_router(chat_router)
app.include_router(nlp_router)
