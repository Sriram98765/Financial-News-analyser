import unittest
from unittest.mock import Mock

from backend.nlp.finbert import (
    FinBERTError,
    predict_finbert_predictions,
    predict_finbert_sentiments,
)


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

if __name__ == "__main__":
    unittest.main()
