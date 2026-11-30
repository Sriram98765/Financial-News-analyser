from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.nlp.finbert import FinBERTError, load_finbert_model, predict_finbert_predictions
from backend.nlp.sentiment import load_sentiment_model, predict_sentiments

router = APIRouter(prefix="/api/sentiment", tags=["sentiment"])
_finbert_model = None


class SentimentRequest(BaseModel):
    texts: list[str] = Field(min_length=1)
    model: str = "finbert"


@router.post("/predict")
def predict(request: SentimentRequest):
    global _finbert_model
    texts = [text.strip() for text in request.texts if isinstance(text, str) and text.strip()]
    if not texts:
        raise HTTPException(status_code=400, detail="At least one non-empty text is required.")

    try:
        if request.model.lower() in ("finbert", "finbert-torch"):
            if _finbert_model is None:
                _finbert_model = load_finbert_model()
            predictions = predict_finbert_predictions(_finbert_model, texts)
            model_name = "FinBERT"
        else:
            pipeline = load_sentiment_model()
            labels = predict_sentiments(pipeline, texts)
            scores = []
            if hasattr(pipeline, "predict_proba"):
                probabilities = pipeline.predict_proba(texts)
                for label, row in zip(labels, probabilities):
                    index = list(pipeline.classes_).index(label)
                    scores.append(float(row[index]))
            else:
                scores = [1.0] * len(labels)
            predictions = [{"label": label, "score": score} for label, score in zip(labels, scores)]
            model_name = "TF-IDF + Logistic Regression"
        return {"model": model_name, "predictions": predictions}
    except (FinBERTError, OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
