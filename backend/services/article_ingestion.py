import csv
import io
from datetime import datetime

from backend.models.article import Article

RECOGNIZED_COLUMNS = {"title", "content", "source", "company", "published_at", "url"}


class CSVIngestionError(ValueError):
    pass


def parse_articles_csv(content: bytes) -> list[Article]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CSVIngestionError("CSV must be UTF-8 encoded") from exc

    try:
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        if not reader.fieldnames:
            raise CSVIngestionError("CSV must include a header row")

        headers = [header.strip().lower() for header in reader.fieldnames]
        if any(not header for header in headers):
            raise CSVIngestionError("CSV headers must not be empty")
        if len(headers) != len(set(headers)):
            raise CSVIngestionError("CSV headers must be unique")
        if "title" not in headers:
            raise CSVIngestionError("CSV must include a 'title' column")

        reader.fieldnames = headers
        articles = []
        for row_number, row in enumerate(reader, start=2):
            if None in row:
                raise CSVIngestionError(f"Row {row_number} has more values than the header")

            title = (row.get("title") or "").strip()
            if not title:
                raise CSVIngestionError(f"Row {row_number} is missing a title")

            published_at = (row.get("published_at") or "").strip()
            try:
                parsed_date = (
                    datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                    if published_at
                    else None
                )
            except ValueError as exc:
                raise CSVIngestionError(
                    f"Row {row_number} has an invalid published_at value"
                ) from exc

            values = {
                column: (row.get(column) or "").strip() or None
                for column in RECOGNIZED_COLUMNS - {"title", "published_at"}
            }
            articles.append(
                Article(title=title, published_at=parsed_date, **values)
            )
    except csv.Error as exc:
        raise CSVIngestionError(f"Invalid CSV: {exc}") from exc

    if not articles:
        raise CSVIngestionError("CSV must contain at least one article row")
    return articles
