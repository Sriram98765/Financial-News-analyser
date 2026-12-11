import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import httpx

from backend.models.article import Article
from backend.services.news import (
    deduplicate_articles,
    company_relevance,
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
    def test_company_relevance_rejects_fruit_and_accepts_apple_company_context(self):
        fruit = Article(title="Apple pie recipes for autumn")
        earnings = Article(title="Apple shares rise after earnings beat")
        self.assertFalse(company_relevance(fruit, "Apple Inc.", "AAPL", ["Apple"])[0])
        self.assertTrue(company_relevance(earnings, "Apple Inc.", "AAPL", ["Apple"])[0])

    def test_company_news_query_is_scoped_and_provider_failures_are_isolated(self):
        from backend.services.news import fetch_company_news
        with patch.dict("os.environ", {"NEWS_API_KEY": "", "NEWSDATA_API_KEY": "", "RSS_FEEDS": ""}):
            with patch("backend.services.news._newsdata_articles", side_effect=Exception("offline")):
                articles, statuses, errors = fetch_company_news("Apple Inc.", "AAPL", ["Apple"])
        self.assertEqual(articles, [])
        self.assertEqual({row["source"] for row in statuses}, {"NewsAPI", "NewsData.io", "RSS"})
        self.assertTrue(any(row["status"] == "not_configured" for row in statuses))

    def test_parses_newsdata_articles_into_common_schema(self):
        request = httpx.Request("GET", "https://newsdata.io/api/1/news")
        payload = {"status": "success", "results": [{
            "title": "ACME expands operations", "description": "Company update",
            "source_name": "Example News", "pubDate": "2026-11-26T10:00:00Z",
            "link": "https://example.com/acme",
        }]}
        with patch("backend.services.news.httpx.get", return_value=httpx.Response(200, json=payload, request=request)):
            from backend.services.news import _newsdata_articles
            articles = _newsdata_articles("test-key", '"ACME"')
        self.assertEqual(articles[0].provider, "newsdata")
        self.assertEqual(articles[0].source, "Example News")
        self.assertEqual(articles[0].published_at, datetime(2026, 11, 26, 10, 0, tzinfo=timezone.utc))

    def test_newsdata_failure_does_not_discard_rss_results(self):
        request = httpx.Request("GET", "https://feeds.example.test/rss")
        def fake_get(url, **kwargs):
            if "newsdata.io" in url:
                raise httpx.ConnectError("unavailable", request=httpx.Request("GET", url))
            return httpx.Response(200, content=RSS_CONTENT, request=request)
        with patch.dict("os.environ", {"NEWSDATA_API_KEY": "test-key"}, clear=False):
            with patch("backend.services.news.httpx.get", side_effect=fake_get):
                result = fetch_news(provider="rss", rss_feeds=["https://feeds.example.test/rss"])
        self.assertEqual(len(result.articles), 1)
        self.assertTrue(any("NewsData.io failed" in error for error in result.errors))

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
            if "newsdata.io" in url:
                return httpx.Response(200, json={"status": "success", "results": []}, request=httpx.Request("GET", url))
            self.assertTrue(kwargs["follow_redirects"])
            self.assertIsInstance(kwargs["timeout"], httpx.Timeout)
            return httpx.Response(200, content=RSS_CONTENT, request=request)

        with patch("backend.services.news.httpx.get", side_effect=fake_get):
            result = fetch_news(
                provider="rss",
                rss_feeds=["https://one.example.test/rss", "https://two.example.test/rss"],
            )
        self.assertEqual(sum("newsdata.io" not in url for url in requested), 2)
        self.assertEqual(len(result.articles), 1)

    def test_falls_back_to_rss_when_newsapi_request_fails(self):
        request = httpx.Request("GET", "https://feeds.example.test/rss")

        def fake_get(url, **kwargs):
            if "newsdata.io" in url:
                return httpx.Response(200, json={"status": "success", "results": []}, request=httpx.Request("GET", url))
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
            if "newsdata.io" in url:
                return httpx.Response(200, json={"status": "success", "results": []}, request=httpx.Request("GET", url))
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
            if "newsdata.io" in url:
                return httpx.Response(200, json={"status": "success", "results": []}, request=httpx.Request("GET", url))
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
