import os
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from backend.database.mongo import MongoNewsStore, _article_id, mongo_settings_from_env
from backend.models.article import Article


class MongoPersistenceTests(unittest.TestCase):
    @patch.dict(os.environ, {"MONGODB_URI": ""})
    def test_mongo_is_disabled_without_a_uri(self):
        self.assertIsNone(mongo_settings_from_env())

    def test_configured_settings_use_safe_defaults_without_returning_other_env_values(self):
        with patch.dict(os.environ, {
            "MONGODB_URI": "mongodb://example.invalid",
            "MONGODB_DATABASE": "",
            "MONGODB_ARTICLES_COLLECTION": "",
            "MONGODB_REFRESH_COLLECTION": "",
        }, clear=True):
            settings = mongo_settings_from_env()

        self.assertEqual(settings["database"], "financial_news")
        self.assertEqual(settings["articles_collection"], "articles")
        self.assertEqual(settings["refresh_collection"], "refresh_history")

    def test_article_id_is_stable_for_repeated_article_urls(self):
        first = Article(title="Market update", url="https://example.com/story#top")
        repeated = Article(title="Different cached title", url="https://example.com/story")

        self.assertEqual(_article_id(first), _article_id(repeated))

    @patch("pymongo.MongoClient")
    def test_refresh_history_and_article_analysis_are_upserted(self, client_factory):
        client = MagicMock()
        client_factory.return_value = client
        database = MagicMock()
        client.__getitem__.return_value = database
        articles_collection = MagicMock()
        refresh_collection = MagicMock()
        database.__getitem__.side_effect = lambda name: {
            "articles": articles_collection,
            "refresh_history": refresh_collection,
        }[name]
        store = MongoNewsStore(
            "mongodb://example.invalid",
            "financial_news",
            "articles",
            "refresh_history",
        )
        article = Article(
            title="Company raises outlook",
            source="Example source",
            published_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            url="https://example.com/story",
        )
        fetched_at = datetime(2026, 1, 2, tzinfo=timezone.utc)

        store.save_refresh("rss", fetched_at, 1, [])
        stored_count = store.upsert_articles(
            [article],
            ["positive"],
            [0.72],
            [{"entities": [{"text": "Company", "label": "ORG"}]}],
            "rss",
            analyzed_at=fetched_at,
        )

        self.assertEqual(stored_count, 1)
        refresh_collection.insert_one.assert_called_once()
        articles_collection.bulk_write.assert_called_once()
        client.admin.command.assert_called_once_with("ping")
        store.close()
        client.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
