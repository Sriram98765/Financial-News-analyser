"""Reproducible evaluation helpers for the supplied Sentences_AllAgree corpus."""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from backend.preprocessing.text import normalize_text

DATASET_PATH = Path(__file__).resolve().parents[2] / "datasets" / "raw" / "Sentences_AllAgree.txt"
LABELS = ("negative", "neutral", "positive")
_result: dict[str, Any] | None = None


def load_labeled_sentences(path: Path = DATASET_PATH) -> list[tuple[str, str]]:
    rows = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or "@" not in line:
            continue
        text, label = line.rsplit("@", 1)
        label = label.strip().casefold()
        text = normalize_text(text)
        if text and label in LABELS:
            rows.append((text, label))
    return rows


def dataset_info() -> dict[str, Any]:
    rows = load_labeled_sentences()
    counts = Counter(label for _, label in rows)
    return {"available": DATASET_PATH.exists(), "path": str(DATASET_PATH), "samples": len(rows),
            "labels": {label: counts.get(label, 0) for label in LABELS},
            "split": "fixed index split: test rows where index modulo 10 is 0 or 1; remaining rows are development-only",
            "metrics": _result}


def _metrics(expected: Sequence[str], predicted: Sequence[str]) -> dict[str, Any]:
    matrix = {actual: {label: 0 for label in LABELS} for actual in LABELS}
    for actual, guess in zip(expected, predicted):
        if actual in matrix and guess in matrix[actual]:
            matrix[actual][guess] += 1
    per_class = {}
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[actual][label] for actual in LABELS if actual != label)
        fn = sum(matrix[label][guess] for guess in LABELS if guess != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}
    accuracy = sum(expected[i] == predicted[i] for i in range(min(len(expected), len(predicted)))) / len(expected) if expected else 0.0
    return {"accuracy": accuracy, "per_class": per_class, "confusion_matrix": matrix,
            "test_samples": len(expected), "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "method": "pretrained FinBERT inference on a deterministic held-out test slice; no training performed"}


def run_evaluation(classifier: Any) -> dict[str, Any]:
    global _result
    rows = load_labeled_sentences()
    test = [(text, label) for index, (text, label) in enumerate(rows) if index % 10 in (0, 1)]
    from backend.nlp.finbert import predict_finbert_predictions
    predictions = predict_finbert_predictions(classifier, [text for text, _ in test])
    _result = _metrics([label for _, label in test], [item["label"] for item in predictions])
    return _result
