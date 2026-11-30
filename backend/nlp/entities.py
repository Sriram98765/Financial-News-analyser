from typing import Any, Sequence

from backend.models.article import Article

ENTITY_MODEL_NAME = "en_core_web_sm"
ENTITY_LABELS = {"ORG", "MONEY", "PERCENT"}


class EntityModelError(RuntimeError):
    pass


def load_entity_model() -> Any:
    try:
        import spacy
    except ImportError as exc:
        raise EntityModelError("Entity extraction requires spaCy.") from exc

    try:
        return spacy.load(ENTITY_MODEL_NAME)
    except OSError as exc:
        raise EntityModelError(
            f"spaCy model {ENTITY_MODEL_NAME!r} is missing. "
            f"Install it with: python -m spacy download {ENTITY_MODEL_NAME}"
        ) from exc


def extract_entities(model: Any, texts: Sequence[str]) -> list[list[dict[str, str]]]:
    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("Entity input must contain non-empty text.")
    if not texts:
        return []

    try:
        documents = model.pipe(list(texts), batch_size=32)
    except (RuntimeError, ValueError) as exc:
        raise EntityModelError(
            f"Entity extraction failed ({type(exc).__name__})."
        ) from exc

    results = []
    for document in documents:
        entities = []
        seen = set()
        for entity in document.ents:
            if entity.label_ not in ENTITY_LABELS:
                continue
            text = " ".join(entity.text.split())
            key = (entity.label_, text.casefold())
            if text and key not in seen:
                seen.add(key)
                entities.append({"text": text, "label": entity.label_})
        results.append(entities)

    if len(results) != len(texts):
        raise EntityModelError("spaCy returned an unexpected number of documents.")
    return results


def analyze_article_entities(
    model: Any,
    articles: Sequence[Article],
) -> list[dict[str, Any]]:
    texts = [
        " ".join(part for part in (article.title, article.content) if part)
        for article in articles
    ]
    entities_by_article = extract_entities(model, texts)
    return [
        {
            "title": article.title,
            "source": article.source,
            "company": article.company,
            "published_at": (
                article.published_at.isoformat() if article.published_at else None
            ),
            "url": article.url,
            "entities": entities,
        }
        for article, entities in zip(articles, entities_by_article)
    ]
