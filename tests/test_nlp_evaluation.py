import unittest
from pathlib import Path
from unittest.mock import patch

from backend.nlp.evaluation import _metrics, load_labeled_sentences


class NlpEvaluationTests(unittest.TestCase):
    def test_parses_supplied_labeled_sentence_format(self):
        path = Path('datasets/raw/Sentences_AllAgree.txt')
        rows = load_labeled_sentences(path)
        self.assertGreater(len(rows), 2000)
        self.assertEqual({label for _, label in rows}, {'positive', 'neutral', 'negative'})

    def test_metrics_include_per_class_and_confusion_matrix(self):
        result = _metrics(['positive', 'neutral', 'negative'], ['positive', 'negative', 'negative'])
        self.assertAlmostEqual(result['accuracy'], 2 / 3)
        self.assertEqual(result['per_class']['positive']['support'], 1)
        self.assertEqual(result['confusion_matrix']['neutral']['negative'], 1)


if __name__ == '__main__':
    unittest.main()
