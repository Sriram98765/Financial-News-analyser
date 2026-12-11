"""Lightweight, inspectable financial NLP features built on existing spaCy/FinBERT."""
import re
from collections import Counter
from typing import Any

from backend.nlp.entities import EntityModelError, extract_entities

TOPICS = {
    "earnings": ("earnings", "revenue", "profit", "quarter", "guidance", "forecast"),
    "stock market": ("shares", "stock", "equity", "market", "index", "trading"),
    "banking": ("bank", "lending", "loan", "deposit", "credit", "interest rate"),
    "economy": ("inflation", "gdp", "economy", "employment", "recession", "central bank"),
    "technology": ("technology", "software", "semiconductor", "cloud", "artificial intelligence", "chip"),
    "cryptocurrency": ("bitcoin", "crypto", "ethereum", "blockchain", "token"),
    "corporate events": ("merger", "acquisition", "acquire", "layoff", "dividend", "investigation"),
}
EVENTS = {
    "earnings announcement": ("earnings", "quarterly results", "profit report", "revenue report"),
    "merger": ("merger", "merge with"), "acquisition": ("acquire", "acquisition", "takeover"),
    "layoffs": ("layoff", "job cuts", "workforce reduction"), "dividend": ("dividend", "payout"),
    "regulatory investigation": ("investigation", "regulator", "regulatory probe", "antitrust"),
}
ASPECTS = ("revenue", "profit", "sales", "debt", "business outlook", "earnings", "cash flow", "dividend")
MONEY_RE = re.compile(r"(?:[$€£₹]\s?\d[\d,.]*\s?(?:m|bn|million|billion|thousand)?|\d[\d,.]*\s?(?:million|billion|mn|bn)\s?(?:dollars|rupees|euros|pounds)?)", re.I)
PERCENT_RE = re.compile(r"(?<!\w)\d+(?:\.\d+)?\s?%")


def _terms(text: str, mapping: dict[str, tuple[str, ...]]) -> list[dict[str, Any]]:
    lowered = text.casefold()
    found = []
    for label, terms in mapping.items():
        matches = [term for term in terms if term in lowered]
        if matches: found.append({"label": label, "evidence": matches})
    return found


def extract_financial_entities(text: str, entity_model: Any = None) -> list[dict[str, str]]:
    if not text.strip(): return []
    entities = []
    if entity_model is not None:
        try: entities.extend(extract_entities(entity_model, [text])[0])
        except (EntityModelError, ValueError): pass
    for match in MONEY_RE.findall(text): entities.append({"text": match.strip(), "label": "MONEY"})
    for match in PERCENT_RE.findall(text): entities.append({"text": match.strip(), "label": "PERCENT"})
    seen = set(); result = []
    for entity in entities:
        key = (entity["label"], entity["text"].casefold())
        if key not in seen: seen.add(key); result.append(entity)
    return result


def _aspect_sentiment(text: str, aspect: str, predictor: Any = None) -> dict[str, Any]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    evidence = [sentence.strip() for sentence in sentences if aspect in sentence.casefold()]
    if not evidence: return {"aspect": aspect, "sentiment": None, "score": None, "evidence": []}
    prediction = None
    if predictor is not None:
        from backend.nlp.finbert import predict_finbert_predictions
        try: prediction = predict_finbert_predictions(predictor, [" ".join(evidence)[:4000]])[0]
        except Exception: prediction = None
    return {"aspect": aspect, "sentiment": prediction["label"] if prediction else None, "score": prediction["score"] if prediction else None, "evidence": evidence[:2]}


def analyze_article(title: str, content: str | None, entity_model: Any = None, sentiment_model: Any = None) -> dict[str, Any]:
    body = " ".join(part for part in (title, content or "") if part).strip()
    headline_prediction = body_prediction = None
    if sentiment_model is not None:
        from backend.nlp.finbert import predict_finbert_predictions
        try:
            headline_prediction = predict_finbert_predictions(sentiment_model, [title])[0]
            body_prediction = predict_finbert_predictions(sentiment_model, [content or title])[0]
        except Exception: pass
    return {
        "entities": extract_financial_entities(body, entity_model),
        "topics": _terms(body, TOPICS), "events": _terms(body, EVENTS),
        "aspects": [_aspect_sentiment(body, aspect, sentiment_model) for aspect in ASPECTS if aspect in body.casefold()],
        "headline_sentiment": headline_prediction, "article_sentiment": body_prediction,
        "framing_difference": bool(headline_prediction and body_prediction and headline_prediction["label"] != body_prediction["label"]),
    }


def duplicate_similarity(first: str, second: str) -> float:
    left = set(re.findall(r"[a-z0-9]+", first.casefold())); right = set(re.findall(r"[a-z0-9]+", second.casefold()))
    return len(left & right) / len(left | right) if left and right else 0.0


def evaluation_status() -> dict[str, Any]:
    from backend.nlp.evaluation import dataset_info
    info = dataset_info()
    info.update({"reason": "Labeled corpus is available. Run evaluation to calculate held-out FinBERT metrics; this does not train the model.", "calibration": None, "learning_curves": None, "bias_variance": "Not applicable: this workflow evaluates a fixed pretrained model and does not fit parameters."})
    return info
