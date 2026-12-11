import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from backend.models.article import Article
from backend.services import newsroom


def article(title, *, provider="newsapi", source="Market Wire", url=None, days=0, content="Company shares and market earnings"):
    url = url or "https://example.test/" + "-".join(title.casefold().split())
    return Article(title=title, provider=provider, source=source, url=url, content=content,
                   published_at=datetime.now(timezone.utc) - timedelta(days=days))


class NewsroomTests(unittest.TestCase):
    def test_deduplicates_tracking_urls_and_retains_provider_attribution(self):
        one = article("Acme shares rise after earnings", provider="newsapi", url="https://example.test/story?utm_source=x")
        two = article("Acme shares rise after earnings", provider="newsdata", source="example.test", url="https://example.test/story?utm_campaign=y")
        grouped = newsroom._group_articles([one, two])
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]["duplicate_count"], 1)
        self.assertEqual({entry["provider"] for entry in grouped[0]["related_coverage"]}, {"newsapi", "newsdata"})

    def test_financial_filter_and_categories_do_not_promote_unrelated_articles(self):
        finance = article("Inflation slows as central bank reviews interest rates")
        unrelated = article("Local weather forecast predicts heavy rain", content="Rainfall expected this weekend")
        self.assertTrue(newsroom._is_financial(finance))
        self.assertIn("Global Economy", newsroom._article_categories(finance))
        self.assertFalse(newsroom._is_financial(unrelated))

    def test_feed_filters_and_pagination(self):
        old = newsroom._group_articles([article("Acme reports quarterly earnings beat", days=2), article("Central bank revises inflation outlook", days=1)])
        for item in old:
            item["sentiment"] = "positive"
            item["sentiment_status"] = "complete"
        with patch.dict(newsroom._store, {"articles": old, "provider_status": [], "errors": [], "fetched_at": None,
                                          "refresh_status": "complete", "sentiment_status": "complete", "sentiment_error": None}):
            result = newsroom.feed_page(sentiment="positive", page=2, page_size=1, sort="newest")
            self.assertEqual(result["total"], 2)
            self.assertEqual(len(result["items"]), 1)
            self.assertEqual(result["page"], 2)
            category = newsroom.available_categories()
            self.assertTrue(category)

    def test_feed_search_category_source_and_date_filters(self):
        rows = newsroom._group_articles([
            article("Central bank reviews inflation outlook", source="Market Wire", days=0),
            article("Acme earnings beat lifts shares", source="Company Desk", days=4),
        ])
        with patch.dict(newsroom._store, {"articles": rows, "provider_status": [], "errors": [], "fetched_at": None,
                                          "refresh_status": "complete", "sentiment_status": "complete", "sentiment_error": None}):
            result = newsroom.feed_page(category="Global Economy", source="Market Wire", query="inflation",
                                        date_from=date.today() - timedelta(days=1), date_to=date.today())
        self.assertEqual(result["total"], 1)
        self.assertIn("Central bank", result["items"][0]["title"])

    def test_article_detail_marks_summary_only_and_does_not_invent_body(self):
        row = newsroom._group_articles([article("Acme shares rally after quarterly earnings")])[0]
        with patch.dict(newsroom._store, {"articles": [row]}):
            detail = newsroom.article_detail(row["article_id"])
        self.assertEqual(detail["content_status"], "summary_only")
        self.assertEqual(detail["reading_content"], row["content"])
        self.assertIsNone(detail["full_content"])

    def test_configured_sources_fail_independently(self):
        with patch.dict("os.environ", {"NEWS_API_KEY": "", "NEWSDATA_API_KEY": "test-key", "RSS_FEEDS": "", "IR_RSS_FEEDS": "", "REGULATORY_RSS_FEEDS": ""}, clear=False):
            with patch.object(newsroom.news_service, "_newsdata_articles", side_effect=RuntimeError("offline")):
                rows, statuses, errors = newsroom.fetch_all_sources()
        self.assertEqual(rows, [])
        by_name = {item["source"]: item["status"] for item in statuses}
        self.assertEqual(by_name["NewsData.io"], "error")
        self.assertEqual(by_name["Financial RSS"], "not_configured")
        self.assertTrue(errors)


if __name__ == "__main__":
    unittest.main()
