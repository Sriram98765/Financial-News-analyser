from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Sequence

from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split

from backend.nlp.finbert import (
    FINBERT_MODEL_ID,
    FINBERT_REVISION,
    predict_finbert_sentiments,
)
from backend.nlp.sentiment import predict_sentiments

ROOT = Path(__file__).resolve().parents[2]
PHRASEBANK_PATH = ROOT / "datasets" / "raw" / "Sentences_AllAgree.txt"
LABELS = ("negative", "neutral", "positive")
TEST_SIZE = 0.2
RANDOM_STATE = 42


def load_phrasebank_test_split(
    path: Path = PHRASEBANK_PATH,
) -> tuple[list[str], list[str], int]:
    texts = []
    labels = []
    seen = set()
    for line_number, line in enumerate(path.read_text(encoding="cp1252").splitlines(), 1):
        if not line.strip():
            continue
        try:
            text, label = line.rsplit("@", 1)
        except ValueError as exc:
            raise ValueError(
                f"PhraseBank row {line_number} has no sentiment label."
            ) from exc

        label = label.strip().casefold()
        if not text.strip() or label not in LABELS:
            raise ValueError(f"PhraseBank row {line_number} is invalid.")
        record = (text, label)
        if record in seen:
            continue
        seen.add(record)
        texts.append(text)
        labels.append(label)

    if not texts:
        raise ValueError("The Financial PhraseBank dataset is empty.")

    _, test_texts, _, test_labels = train_test_split(
        texts,
        labels,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=labels,
    )
    return list(test_texts), list(test_labels), len(texts)


def _metrics(labels: Sequence[str], predictions: Sequence[str]) -> dict[str, Any]:
    precision, recall, f1, support = precision_recall_fscore_support(
        labels,
        predictions,
        labels=LABELS,
        zero_division=0,
    )
    macro_precision, macro_recall, macro_f1, _ = precision_recall_fscore_support(
        labels,
        predictions,
        labels=LABELS,
        average="macro",
        zero_division=0,
    )
    per_class = {
        label: {
            "precision": float(precision[index]),
            "recall": float(recall[index]),
            "f1": float(f1[index]),
            "support": int(support[index]),
        }
        for index, label in enumerate(LABELS)
    }
    return {
        "accuracy": float(accuracy_score(labels, predictions)),
        "precision_macro": float(macro_precision),
        "recall_macro": float(macro_recall),
        "f1_macro": float(macro_f1),
        "per_class": per_class,
        "confusion_matrix": confusion_matrix(
            labels,
            predictions,
            labels=LABELS,
        ).tolist(),
    }


def _incorrect_predictions(
    texts: Sequence[str],
    labels: Sequence[str],
    predictions: Sequence[str],
) -> list[dict[str, str]]:
    return [
        {"sentence": text, "actual": actual, "predicted": predicted}
        for text, actual, predicted in zip(texts, labels, predictions)
        if actual != predicted
    ]


def evaluate_sentiment_models(
    baseline_model: Any,
    finbert_classifier: Any,
) -> dict[str, Any]:
    texts, labels, dataset_rows = load_phrasebank_test_split(PHRASEBANK_PATH)
    baseline_predictions = predict_sentiments(baseline_model, texts)
    finbert_predictions = predict_finbert_sentiments(finbert_classifier, texts)

    return {
        "dataset": str(PHRASEBANK_PATH.relative_to(ROOT)),
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_rows": dataset_rows,
        "test_rows": len(texts),
        "test_size": TEST_SIZE,
        "random_state": RANDOM_STATE,
        "stratified": True,
        "comparison_validity": "exploratory_only",
        "finbert_revision": FINBERT_REVISION,
        "comparison_warning": (
            "ProsusAI/finbert was fine-tuned on Financial PhraseBank. "
            "Its scores on this dataset may include training-data overlap and "
            "must not be treated as an independent comparison."
        ),
        "models": {
            "TF-IDF + Logistic Regression": {
                "model_id": "artifacts/models/tfidf_logistic.joblib",
                "metrics": _metrics(labels, baseline_predictions),
                "incorrect_predictions": _incorrect_predictions(
                    texts,
                    labels,
                    baseline_predictions,
                ),
            },
            "FinBERT": {
                "model_id": FINBERT_MODEL_ID,
                "metrics": _metrics(labels, finbert_predictions),
                "incorrect_predictions": _incorrect_predictions(
                    texts,
                    labels,
                    finbert_predictions,
                ),
            },
        },
    }
