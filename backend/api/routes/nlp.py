from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.auth import current_user_id
from backend.nlp.features import analyze_article, duplicate_similarity, evaluation_status
from backend.services.gemini import GeminiError, generate_response

router = APIRouter(prefix="/api/nlp", tags=["nlp"])


class ArticleRequest(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    content: str | None = Field(default=None, max_length=30000)


class SimilarityRequest(BaseModel):
    first: str = Field(min_length=1, max_length=30000)
    second: str = Field(min_length=1, max_length=30000)


@router.post("/analyze")
def analyze(request: ArticleRequest, user_id: str = Depends(current_user_id)):
    # Models are loaded lazily and reused for the process lifetime.
    import backend.api.routes.news as news_routes
    from backend.nlp.finbert import load_finbert_model
    from backend.nlp.entities import load_entity_model
    global _entity_model
    try:
        warnings = []
        try:
            if _entity_model is None: _entity_model = load_entity_model()
        except Exception as exc:
            warnings.append(f"Entity extraction unavailable ({type(exc).__name__}).")
        if news_routes._finbert_model is None:
            try: news_routes._finbert_model = load_finbert_model()
            except Exception as exc: warnings.append(f"FinBERT unavailable ({type(exc).__name__}); aspect sentiment is unavailable.")
        result = analyze_article(request.title, request.content, _entity_model, news_routes._finbert_model)
        result["warnings"] = warnings
        return result
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"NLP analysis unavailable ({type(exc).__name__}).") from exc


@router.post("/duplicate-similarity")
def similarity(request: SimilarityRequest, user_id: str = Depends(current_user_id)):
    return {"similarity": duplicate_similarity(request.first, request.second), "method": "token Jaccard similarity; heuristic, not semantic proof"}


@router.get("/evaluation")
def evaluation(user_id: str = Depends(current_user_id)):
    return evaluation_status()


@router.post("/evaluation/run")
def run_evaluation(user_id: str = Depends(current_user_id)):
    import backend.api.routes.news as news_routes
    from backend.nlp.finbert import FinBERTError, load_finbert_model
    from backend.nlp.evaluation import run_evaluation as evaluate_dataset
    try:
        if news_routes._finbert_model is None:
            news_routes._finbert_model = load_finbert_model()
        return evaluate_dataset(news_routes._finbert_model)
    except (FinBERTError, OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=f"FinBERT evaluation unavailable ({type(exc).__name__}).") from exc


@router.post("/summarize")
def summarize(request: ArticleRequest, user_id: str = Depends(current_user_id)):
    try:
        result = generate_response([{"role": "user", "content": f"Summarize this financial article in 3 concise bullet points. Do not add facts. Title: {request.title}\nArticle: {request.content or ''}"}])
        return {"summary": result}
    except GeminiError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


_entity_model = None
