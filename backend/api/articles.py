from fastapi import APIRouter, File, HTTPException, UploadFile, status

from backend.models.article import ArticleUploadResponse
from backend.services.article_ingestion import CSVIngestionError, parse_articles_csv

router = APIRouter(prefix="/articles", tags=["articles"])
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.post("/upload", response_model=ArticleUploadResponse)
async def upload_articles(file: UploadFile = File(...)) -> ArticleUploadResponse:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"CSV upload must not exceed {MAX_UPLOAD_BYTES // (1024 * 1024)} MB",
        )

    try:
        articles = parse_articles_csv(content)
    except CSVIngestionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return ArticleUploadResponse(count=len(articles), articles=articles)
