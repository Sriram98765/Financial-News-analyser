from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.nlp.finbert import FinBERTError, load_finbert_model, predict_finbert_predictions

router = APIRouter(prefix="/api/sentiment", tags=["sentiment"])
_finbert_model = None


class SentimentRequest(BaseModel):
    texts: list[str] = Field(min_length=1)


@router.post("/predict")
def predict(request: SentimentRequest):
    global _finbert_model
    texts = [text.strip() for text in request.texts if isinstance(text, str) and text.strip()]
    if not texts:
        raise HTTPException(status_code=400, detail="At least one non-empty text is required.")

    try:
        if _finbert_model is None:
            _finbert_model = load_finbert_model()
        predictions = predict_finbert_predictions(_finbert_model, texts)
        return {"model": "FinBERT", "predictions": predictions}
    except (FinBERTError, OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
