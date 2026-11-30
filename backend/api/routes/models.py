import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

ROOT = Path(__file__).resolve().parents[3]
router = APIRouter(prefix="/api/models", tags=["models"])


def _read_json(relative_path: str):
    path = ROOT / relative_path
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Report not found: {relative_path}")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/status")
def status():
    return {
        "tfidf": (ROOT / "artifacts/models/tfidf_logistic.joblib").exists(),
        "direction": (ROOT / "artifacts/models/stock_direction.joblib").exists(),
        "finbert": False,
        "entities": False,
    }


@router.post("/load")
def load_model(model: str):
    return {"loaded": False, "model": model, "detail": "Use the analysis endpoints to load models lazily."}


@router.get("/baseline-report")
def baseline_report():
    return _read_json("reports/evaluation/tfidf_logistic.json")


@router.get("/direction-report")
def direction_report():
    return _read_json("reports/evaluation/stock_direction.json")


@router.get("/phrasebank-stats")
def phrasebank_stats():
    return _read_json("reports/evaluation/tfidf_logistic.json")


@router.post("/compare")
def compare():
    return _read_json("reports/evaluation/sentiment_model_comparison.json")


@router.get("/comparison-report")
def comparison_report():
    return _read_json("reports/evaluation/sentiment_model_comparison.json")
