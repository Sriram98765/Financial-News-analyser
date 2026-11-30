import json
import unittest
from pathlib import Path

from backend.nlp.sentiment import load_sentiment_model, predict_sentiments

ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "reports" / "evaluation" / "tfidf_logistic.json"


class SentimentInferenceTests(unittest.TestCase):
    def test_saved_pipeline_reproduces_reported_prediction(self):
        report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
        example = report["incorrect_predictions"][0]

        prediction = predict_sentiments(load_sentiment_model(), [example["sentence"]])

        self.assertEqual(prediction, [example["predicted"]])

    def test_rejects_empty_article_text(self):
        with self.assertRaisesRegex(ValueError, "non-empty text"):
            predict_sentiments(load_sentiment_model(), ["   "])

    def test_empty_batch_returns_no_predictions(self):
        self.assertEqual(predict_sentiments(load_sentiment_model(), []), [])


if __name__ == "__main__":
    unittest.main()
