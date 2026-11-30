import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import httpx

from backend.models.article import Article
from backend.services.news import (
    deduplicate_articles,
    fetch_news,
    parse_rss_feed,
)

RSS_CONTENT = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Market Wire</title>
<item><title>ACME reports strong quarterly revenue</title>
<description><![CDATA[<p>Revenue increased.</p>]]></description>
<link>https://news.example.test/acme-results</link>
<pubDate>Thu, 26 Nov 2026 10:00:00 GMT</pubDate>
<company>ACME</company></item>
</channel></rss>"""


class NewsServiceTests(unittest.TestCase):
    def test_parses_rss_article_metadata(self):
        articles = parse_rss_feed(RSS_CONTENT)

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].title, "ACME reports strong quarterly revenue")
        self.assertEqual(articles[0].content, "Revenue increased.")
        self.assertEqual(articles[0].source, "Market Wire")
        self.assertEqual(articles[0].provider, "rss")
        self.assertEqual(articles[0].company, "ACME")
        self.assertEqual(articles[0].url, "https://news.example.test/acme-results")
        self.assertEqual(
            articles[0].published_at,
            datetime(2026, 11, 26, 10, 0, tzinfo=timezone.utc),
        )

    def test_deduplicates_by_article_url_and_normalized_title(self):
        articles = [
            Article(title=" Market rises ", url="https://news.example.test/story#top"),
            Article(title="Market rises", url="https://other.example.test/story"),
            Article(title="Another story", url="https://news.example.test/story#bottom"),
        ]

        unique = deduplicate_articles(articles)

        self.assertEqual([article.title.strip() for article in unique], ["Market rises"])

    def test_fetches_multiple_configured_rss_feeds_and_deduplicates(self):
        request = httpx.Request("GET", "https://feeds.example.test/rss")
        requested = []

        def fake_get(url, **kwargs):
            requested.append(url)
            self.assertTrue(kwargs["follow_redirects"])
            self.assertIsInstance(kwargs["timeout"], httpx.Timeout)
            return httpx.Response(200, content=RSS_CONTENT, request=request)

        with patch("backend.services.news.httpx.get", side_effect=fake_get):
            result = fetch_news(
                provider="rss",
                rss_feeds=["https://one.example.test/rss", "https://two.example.test/rss"],
            )
        self.assertEqual(len(requested), 2)
        self.assertEqual(len(result.articles), 1)

    def test_falls_back_to_rss_when_newsapi_request_fails(self):
        request = httpx.Request("GET", "https://feeds.example.test/rss")

        def fake_get(url, **kwargs):
            if url.startswith("https://newsapi.org"):
                raise httpx.ConnectError("unavailable", request=request)
            return httpx.Response(200, content=RSS_CONTENT, request=request)

        with patch("backend.services.news.httpx.get", side_effect=fake_get):
            result = fetch_news(
                provider="newsapi",
                rss_feeds=["https://feeds.example.test/rss"],
                api_key="test-key",
            )

        self.assertEqual(result.provider, "rss fallback")
        self.assertEqual(len(result.articles), 1)
        self.assertTrue(any("NewsAPI failed" in error for error in result.errors))
        self.assertNotIn("test-key", " ".join(result.errors))

    def test_uses_newsapi_fields_without_exposing_api_key_in_url(self):
        request = httpx.Request("GET", "https://newsapi.org/v2/everything")
        payload = {
            "status": "ok",
            "articles": [
                {
                    "title": "Bank shares rise",
                    "description": "Stocks advanced.",
                    "source": {"name": "Market Wire"},
                    "publishedAt": "2026-11-26T10:00:00Z",
                    "url": "https://news.example.test/banks",
                }
            ],
        }

        def fake_get(url, **kwargs):
            self.assertNotIn("test-key", str(kwargs.get("params")))
            self.assertEqual(kwargs["headers"]["X-Api-Key"], "test-key")
            return httpx.Response(200, json=payload, request=request)

        with patch("backend.services.news.httpx.get", side_effect=fake_get):
            result = fetch_news(
                provider="newsapi",
                rss_feeds=[],
                api_key="test-key",
            )

        self.assertEqual(result.provider, "newsapi")
        self.assertEqual(result.articles[0].source, "Market Wire")
        self.assertEqual(result.articles[0].provider, "newsapi")
        self.assertEqual(result.articles[0].content, "Stocks advanced.")
        self.assertEqual(result.articles[0].url, "https://news.example.test/banks")

    def test_reports_newsapi_error_code_and_message_without_exposing_key(self):
        request = httpx.Request("GET", "https://newsapi.org/v2/everything")

        def fake_get(url, **kwargs):
            return httpx.Response(
                401,
                json={
                    "status": "error",
                    "code": "apiKeyInvalid",
                    "message": "The supplied API key is invalid.",
                },
                request=request,
            )

        with patch("backend.services.news.httpx.get", side_effect=fake_get):
            result = fetch_news(
                provider="newsapi",
                rss_feeds=[],
                api_key="test-key",
            )

        errors = " ".join(result.errors)
        self.assertIn("HTTP 401", errors)
        self.assertIn("apiKeyInvalid", errors)
        self.assertNotIn("test-key", errors)

    def test_reports_missing_rss_configuration(self):
        result = fetch_news(provider="rss", rss_feeds=[])

        self.assertEqual(result.articles, [])
        self.assertTrue(any("RSS_FEEDS" in error for error in result.errors))


if __name__ == "__main__":
    unittest.main()
