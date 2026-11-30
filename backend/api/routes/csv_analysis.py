from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.nlp.sentiment import load_sentiment_model, predict_sentiments
from backend.services.article_ingestion import CSVIngestionError, parse_articles_csv

router = APIRouter(prefix="/api/csv", tags=["csv"])


@router.post("/upload")
async def upload(file: UploadFile = File(...)):
    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="CSV upload must not exceed 10 MB.")
    try:
        articles = parse_articles_csv(content)
        model = load_sentiment_model()
        labels = predict_sentiments(model, [article.title for article in articles])
        probabilities = model.predict_proba([article.title for article in articles])
        scores = []
        for label, row in zip(labels, probabilities):
            index = list(model.classes_).index(label)
            scores.append(float(row[index]))
        return {
            "count": len(articles),
            "articles": [
                {
                    **article.model_dump(mode="json"),
                    "sentiment": label,
                    "sentiment_score": score,
                }
                for article, label, score in zip(articles, labels, scores)
            ],
        }
    except CSVIngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=f"Baseline model unavailable ({type(exc).__name__}).") from exc
