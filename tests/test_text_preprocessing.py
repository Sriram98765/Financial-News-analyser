import unittest

from backend.preprocessing.text import normalize_text, tokenize_financial_text


class TextPreprocessingTests(unittest.TestCase):
    def test_removes_html_noise_and_collapses_whitespace(self):
        text = (
            "<p>ACME's Q4 revenue rose 12.5% &amp; beat estimates.</p>"
            "<script>tracking code</script> https://example.com report@example.com"
        )

        self.assertEqual(
            normalize_text(text),
            "ACME's Q4 revenue rose 12.5% & beat estimates.",
        )

    def test_preserves_financial_comparisons_and_numbers(self):
        self.assertEqual(
            normalize_text("EPS < $5; sales reached $1,200.50."),
            "EPS < $5; sales reached $1,200.50.",
        )

    def test_tokenizer_preserves_tickers_and_financial_values(self):
        self.assertEqual(
            tokenize_financial_text("AAPL gained 12.5% after $1,200.50 revenue, +5bps."),
            ["AAPL", "gained", "12.5%", "after", "$1,200.50", "revenue", "+5bps"],
        )

    def test_handles_missing_text(self):
        self.assertEqual(normalize_text(None), "")
        self.assertEqual(tokenize_financial_text(None), [])


if __name__ == "__main__":
    unittest.main()
