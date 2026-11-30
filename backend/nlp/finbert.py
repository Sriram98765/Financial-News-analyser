from pathlib import Path
from typing import Any, Sequence


FINBERT_MODEL_ID = "ProsusAI/finbert"
FINBERT_REVISION = "0bc2ac10dda6929bcb1f77ccc43c7ec5c424f031"
_LABELS = {"negative", "neutral", "positive"}


class FinBERTError(RuntimeError):
    pass


def load_finbert_model() -> Any:
    try:
        from huggingface_hub import snapshot_download
        from huggingface_hub.constants import HF_HOME
        from huggingface_hub.errors import HfHubHTTPError
        from transformers import pipeline
    except ImportError as exc:
        raise FinBERTError(
            "FinBERT requires the torch and transformers dependencies."
        ) from exc

    try:
        model_path = snapshot_download(
            repo_id=FINBERT_MODEL_ID,
            revision=FINBERT_REVISION,
            local_dir=Path(HF_HOME) / "models" / "ProsusAI" / "finbert",
        )
        return pipeline(
            "text-classification",
            model=model_path,
            tokenizer=model_path,
            device=-1,
        )
    except (HfHubHTTPError, OSError, RuntimeError, ValueError) as exc:
        raise FinBERTError(
            f"FinBERT could not be loaded ({type(exc).__name__})."
        ) from exc


def predict_finbert_predictions(
    classifier: Any,
    texts: Sequence[str],
) -> list[dict[str, float | str]]:
    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("Sentiment input must contain non-empty text.")
    if not texts:
        return []

    try:
        outputs = classifier(
            list(texts),
            truncation=True,
            max_length=512,
            batch_size=16,
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise FinBERTError(
            f"FinBERT inference failed ({type(exc).__name__})."
        ) from exc

    if isinstance(outputs, dict):
        outputs = [outputs]
    if not isinstance(outputs, list) or len(outputs) != len(texts):
        raise FinBERTError("FinBERT returned an unexpected number of predictions.")

    predictions = []
    for output in outputs:
        if isinstance(output, list):
            output = output[0] if output else None
        if not isinstance(output, dict):
            raise FinBERTError("FinBERT returned an invalid prediction.")
        label = str(output.get("label", "")).casefold()
        if label not in _LABELS:
            raise FinBERTError(f"FinBERT returned an unsupported label: {label!r}.")
        try:
            score = float(output["score"])
        except (KeyError, TypeError, ValueError) as exc:
            raise FinBERTError("FinBERT returned an invalid prediction score.") from exc
        if not 0.0 <= score <= 1.0:
            raise FinBERTError("FinBERT returned a score outside the 0–1 range.")
        predictions.append({"label": label, "score": score})
    return predictions


def predict_finbert_sentiments(classifier: Any, texts: Sequence[str]) -> list[str]:
    return [
        str(prediction["label"])
        for prediction in predict_finbert_predictions(classifier, texts)
    ]
