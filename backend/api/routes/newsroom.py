from datetime import date

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from backend.services import newsroom as newsroom_service

router = APIRouter(prefix="/api/newsroom", tags=["newsroom"])


@router.get("/feed")
def feed(
    category: str | None = None,
    source: str | None = None,
    sentiment: str | None = None,
    q: str | None = Query(default=None, max_length=160),
    date_from: date | None = None,
    date_to: date | None = None,
    sort: str = Query(default="relevance", pattern="^(newest|relevance)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be on or before date_to.")
    return newsroom_service.feed_page(category=category, source=source, sentiment=sentiment, query=q,
                                      date_from=date_from, date_to=date_to, sort=sort,
                                      page=page, page_size=page_size)


@router.get("/categories")
def categories():
    return {"categories": newsroom_service.available_categories()}


@router.get("/sources")
def sources():
    return newsroom_service.available_sources()


@router.get("/article/{article_id}")
def article(article_id: str):
    result = newsroom_service.article_detail(article_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Article is not in the current newsroom feed.")
    return result


@router.post("/refresh", status_code=202)
def refresh(background_tasks: BackgroundTasks):
    started = newsroom_service.start_refresh()
    if started:
        background_tasks.add_task(newsroom_service.run_refresh_job)
    return {"started": started, **newsroom_service.refresh_status()}
