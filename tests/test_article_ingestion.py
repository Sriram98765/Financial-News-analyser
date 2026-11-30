import unittest
from datetime import datetime, timezone

import httpx

from backend.main import app
from backend.services.article_ingestion import CSVIngestionError, parse_articles_csv


class ArticleIngestionTests(unittest.IsolatedAsyncioTestCase):
    def test_normalizes_article_fields_and_parses_utc_date(self):
        articles = parse_articles_csv(
            b"\xef\xbb\xbftitle,content,source,company,published_at\n"
            b"  Earnings beat  ,  Revenue rose  , Wire, ACME,2025-01-02T03:04:05Z\n"
        )

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0].title, "Earnings beat")
        self.assertEqual(articles[0].content, "Revenue rose")
        self.assertEqual(
            articles[0].published_at,
            datetime(2025, 1, 2, 3, 4, 5, tzinfo=timezone.utc),
        )

    def test_rejects_missing_title_column(self):
        with self.assertRaisesRegex(CSVIngestionError, "title.*column"):
            parse_articles_csv(b"content,source\nRevenue rose,Wire\n")

    def test_rejects_blank_title_with_row_number(self):
        with self.assertRaisesRegex(CSVIngestionError, "Row 2.*title"):
            parse_articles_csv(b"title,source\n ,Wire\n")

    def test_rejects_invalid_publication_date(self):
        with self.assertRaisesRegex(CSVIngestionError, "Row 2.*published_at"):
            parse_articles_csv(b"title,published_at\nHeadline,not-a-date\n")

    async def test_upload_endpoint_returns_normalized_articles(self):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            response = await client.post(
                "/articles/upload",
                files={
                    "file": ("news.csv", b"title,company\nHeadline,ACME\n", "text/csv")
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["articles"][0]["company"], "ACME")

    async def test_upload_endpoint_reports_invalid_csv(self):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            response = await client.post(
                "/articles/upload",
                files={"file": ("news.csv", b"content\nMissing title\n", "text/csv")},
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
