import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

from backend.models.article import Article
from backend.nlp.entities import analyze_article_entities, extract_entities


class EntityExtractionTests(unittest.TestCase):
    def test_extracts_unique_organizations_and_financial_values(self):
        document = SimpleNamespace(
            ents=[
                SimpleNamespace(text="Acme Inc.", label_="ORG"),
                SimpleNamespace(text="ACME INC.", label_="ORG"),
                SimpleNamespace(text="$2.5 million", label_="MONEY"),
                SimpleNamespace(text="12%", label_="PERCENT"),
                SimpleNamespace(text="Taylor", label_="PERSON"),
            ]
        )
        model = Mock()
        model.pipe.return_value = [document]

        result = extract_entities(model, ["Acme reports revenue of $2.5 million, up 12%."])

        self.assertEqual(
            result,
            [[
                {"text": "Acme Inc.", "label": "ORG"},
                {"text": "$2.5 million", "label": "MONEY"},
                {"text": "12%", "label": "PERCENT"},
            ]],
        )
        model.pipe.assert_called_once_with(
            ["Acme reports revenue of $2.5 million, up 12%."],
            batch_size=32,
        )

    def test_analyzes_article_text_and_preserves_article_metadata(self):
        article = Article(
            title="Acme announces earnings",
            content="Revenue reached $10 million.",
            source="Example News",
            published_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            url="https://example.test/article",
        )
        model = Mock()
        model.pipe.return_value = [
            SimpleNamespace(ents=[SimpleNamespace(text="Acme", label_="ORG")])
        ]

        result = analyze_article_entities(model, [article])

        self.assertEqual(result[0]["title"], article.title)
        self.assertEqual(result[0]["published_at"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(result[0]["entities"], [{"text": "Acme", "label": "ORG"}])

    def test_rejects_blank_text_and_empty_batches_are_noops(self):
        model = Mock()

        self.assertEqual(extract_entities(model, []), [])
        with self.assertRaisesRegex(ValueError, "non-empty text"):
            extract_entities(model, ["  "])
        model.pipe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
