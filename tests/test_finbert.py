import json
import unittest
from pathlib import Path
from unittest.mock import Mock

from backend.evaluation.sentiment import (
    evaluate_sentiment_models,
    load_phrasebank_test_split,
)
from backend.nlp.finbert import (
    FinBERTError,
    predict_finbert_predictions,
    predict_finbert_sentiments,
)
from backend.nlp.sentiment import load_sentiment_model

ROOT = Path(__file__).resolve().parents[1]
BASELINE_REPORT_PATH = ROOT / "reports" / "evaluation" / "tfidf_logistic.json"


class FinBERTInferenceTests(unittest.TestCase):
    def test_normalizes_batched_labels(self):
        classifier = Mock(
            return_value=[
                [{"label": "Positive", "score": 0.9}],
                [{"label": "NEUTRAL", "score": 0.8}],
            ]
        )

        predictions = predict_finbert_sentiments(classifier, ["one", "two"])

        self.assertEqual(predictions, ["positive", "neutral"])
        classifier.assert_called_once_with(
            ["one", "two"],
            truncation=True,
            max_length=512,
            batch_size=16,
        )

    def test_empty_batch_does_not_call_classifier(self):
        classifier = Mock()

        self.assertEqual(predict_finbert_sentiments(classifier, []), [])
        classifier.assert_not_called()

    def test_rejects_unknown_model_labels(self):
        with self.assertRaisesRegex(FinBERTError, "unsupported label"):
            predict_finbert_sentiments(
                Mock(return_value=[{"label": "label_0"}]),
                ["article"],
            )

    def test_returns_actual_top_class_probability(self):
        classifier = Mock(return_value=[[{"label": "positive", "score": 0.91}]])
        self.assertEqual(
            predict_finbert_predictions(classifier, ["earnings rose"]),
            [{"label": "positive", "score": 0.91}],
        )

    def test_shared_phrasebank_split_reproduces_baseline_report(self):
        report = json.loads(BASELINE_REPORT_PATH.read_text(encoding="utf-8"))
        texts, labels, dataset_rows = load_phrasebank_test_split()

        self.assertEqual(dataset_rows, 2259)
        self.assertEqual(len(texts), 452)
        self.assertEqual(len(labels), 452)
        comparison = evaluate_sentiment_models(
            load_sentiment_model(),
            lambda batch, **kwargs: [
                [{"label": "neutral", "score": 0.9}] for _ in batch
            ],
        )
        baseline = comparison["models"]["TF-IDF + Logistic Regression"]["metrics"]

        self.assertAlmostEqual(baseline["accuracy"], report["accuracy"])
        self.assertAlmostEqual(baseline["f1_macro"], report["f1_macro"])
        self.assertEqual(
            baseline["confusion_matrix"],
            report["confusion_matrix"]["values"],
        )
        self.assertEqual(comparison["comparison_validity"], "exploratory_only")
        self.assertEqual(
            comparison["finbert_revision"],
            "0bc2ac10dda6929bcb1f77ccc43c7ec5c424f031",
        )
        self.assertIn("fine-tuned on Financial PhraseBank", comparison["comparison_warning"])


if __name__ == "__main__":
    unittest.main()
