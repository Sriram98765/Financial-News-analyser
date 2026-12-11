from datetime import datetime

from pydantic import BaseModel


class Article(BaseModel):
    title: str
    content: str | None = None
    full_content: str | None = None
    author: str | None = None
    source: str | None = None
    provider: str | None = None
    company: str | None = None
    published_at: datetime | None = None
    url: str | None = None
