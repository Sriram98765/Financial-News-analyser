from pathlib import Path
from typing import Sequence

import joblib
from sklearn.pipeline import Pipeline


MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "artifacts"
    / "models"
    / "tfidf_logistic.joblib"
)


def load_sentiment_model(model_path: Path = MODEL_PATH) -> Pipeline:
    return joblib.load(model_path)


def predict_sentiments(model: Pipeline, texts: Sequence[str]) -> list[str]:
    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("Sentiment input must contain non-empty text.")
    if not texts:
        return []
    return [str(label) for label in model.predict(list(texts))]
