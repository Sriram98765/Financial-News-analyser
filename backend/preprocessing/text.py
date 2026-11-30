import re
import unicodedata
from html.parser import HTMLParser

_BLOCK_TAGS = {
    "address",
    "article",
    "blockquote",
    "br",
    "div",
    "footer",
    "h1",
    "h2",
    "h3",
    "li",
    "p",
    "section",
    "tr",
}
_IGNORED_TAGS = {"script", "style"}
_URL_RE = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TOKEN_RE = re.compile(
    r"\$[+-]?\d+(?:,\d{3})*(?:\.\d+)?%?"
    r"|[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?:%|bps)?"
    r"|\$?[^\W\d_][\w]*(?:['’][\w]+)*(?:[.-][\w]+)*",
    re.IGNORECASE,
)


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _IGNORED_TAGS:
            self.ignored_depth += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _IGNORED_TAGS and self.ignored_depth:
            self.ignored_depth -= 1
        elif tag in _BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.ignored_depth:
            self.parts.append(data)


def normalize_text(text: str | None) -> str:
    if not text:
        return ""

    parser = _HTMLTextExtractor()
    parser.feed(unicodedata.normalize("NFKC", text))
    parser.close()
    cleaned = "".join(parser.parts)
    cleaned = _URL_RE.sub(" ", cleaned)
    cleaned = _EMAIL_RE.sub(" ", cleaned)
    cleaned = _CONTROL_RE.sub(" ", cleaned)
    return " ".join(cleaned.split())


def tokenize_financial_text(text: str | None) -> list[str]:
    return _TOKEN_RE.findall(normalize_text(text))
