"""Train the PhraseBank TF-IDF and Logistic Regression baseline."""

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[2]
DATASET_PATH = ROOT / "datasets" / "raw" / "Sentences_AllAgree.txt"
MODEL_PATH = ROOT / "artifacts" / "models" / "tfidf_logistic.joblib"
REPORT_PATH = ROOT / "reports" / "evaluation" / "tfidf_logistic.json"
LABELS = ("negative", "neutral", "positive")
TEST_SIZE = 0.2
RANDOM_STATE = 42


def load_phrasebank(path: Path = DATASET_PATH) -> tuple[list[str], list[str], int]:
    """Parse sentence@label records and drop exact duplicate records."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"Could not read PhraseBank dataset: {path}") from exc
    text = None
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("PhraseBank dataset encoding is not supported.")

    sentences: list[str] = []
    labels: list[str] = []
    seen: set[tuple[str, str]] = set()
    source_rows = 0
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        source_rows += 1
        try:
            sentence, label = line.rsplit("@", 1)
        except ValueError as exc:
            raise ValueError(f"Row {line_number} has no sentiment label.") from exc
        sentence, label = sentence.strip(), label.strip().casefold()
        if not sentence or label not in LABELS:
            raise ValueError(f"Row {line_number} has an empty sentence or invalid label.")
        record = (sentence, label)
        if record not in seen:
            seen.add(record)
            sentences.append(sentence)
            labels.append(label)
    if not sentences:
        raise ValueError("The Financial PhraseBank dataset is empty.")
    if any(count < 2 for count in Counter(labels).values()):
        raise ValueError("Each sentiment class needs at least two records for stratification.")
    return sentences, labels, source_rows


def train_baseline(
    dataset_path: Path = DATASET_PATH,
    model_path: Path = MODEL_PATH,
    report_path: Path = REPORT_PATH,
) -> dict:
    sentences, labels, source_rows = load_phrasebank(dataset_path)
    train_x, test_x, train_y, test_y = train_test_split(
        sentences,
        labels,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=labels,
    )
    model = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=50000, sublinear_tf=True)),
            ("classifier", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=RANDOM_STATE)),
        ]
    )
    model.fit(train_x, train_y)
    predictions = model.predict(test_x).tolist()
    precision, recall, f1, support = precision_recall_fscore_support(
        test_y, predictions, labels=LABELS, zero_division=0
    )
    macro = precision_recall_fscore_support(
        test_y, predictions, labels=LABELS, average="macro", zero_division=0
    )
    report = {
        "model_name": "TF-IDF + Logistic Regression",
        "training_status": "trained",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(dataset_path.relative_to(ROOT)) if dataset_path.is_relative_to(ROOT) else str(dataset_path),
        "dataset_rows": len(sentences),
        "source_rows": source_rows,
        "removed_duplicate_rows": source_rows - len(sentences),
        "class_distribution": dict(Counter(labels)),
        "train_rows": len(train_x),
        "test_rows": len(test_x),
        "test_size": TEST_SIZE,
        "random_state": RANDOM_STATE,
        "model_file": str(model_path.relative_to(ROOT)) if model_path.is_relative_to(ROOT) else str(model_path),
        "accuracy": float(accuracy_score(test_y, predictions)),
        "precision_macro": float(macro[0]),
        "recall_macro": float(macro[1]),
        "f1_macro": float(macro[2]),
        "per_class": {
            label: {"precision": float(precision[i]), "recall": float(recall[i]), "f1": float(f1[i]), "support": int(support[i])}
            for i, label in enumerate(LABELS)
        },
        "confusion_matrix": {
            "labels": list(LABELS),
            "values": confusion_matrix(test_y, predictions, labels=LABELS).tolist(),
        },
        "incorrect_predictions": [
            {"sentence": sentence, "actual": actual, "predicted": predicted}
            for sentence, actual, predicted in zip(test_x, test_y, predictions)
            if actual != predicted
        ],
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Verify the saved artifact through the same loading path used by the app.
    saved_model = joblib.load(model_path)
    if not hasattr(saved_model.named_steps["tfidf"], "vocabulary_"):
        raise RuntimeError("Saved model does not contain a fitted vectorizer.")
    if len(saved_model.predict(test_x[:3])) != min(3, len(test_x)):
        raise RuntimeError("Saved model inference verification failed.")
    return report


if __name__ == "__main__":
    result = train_baseline()
    print(json.dumps({key: result[key] for key in ("training_status", "dataset_rows", "train_rows", "test_rows", "accuracy", "f1_macro", "model_file")}, indent=2))
