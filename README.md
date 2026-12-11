# FinPulse

FinPulse is a React and FastAPI financial news and market research workspace. Its four primary pages are Overview, Financial Newsroom, Company Insights, and Settings. FinBERT is the sole sentiment model. Its labels describe article tone; they do not verify claims or predict prices.

## Run locally

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Run backend tests with `\.venv\Scripts\python.exe -m unittest discover -s tests -v`; build the frontend with `npm run build` from `frontend`. FinBERT downloads its weights on first inference if they are not already cached. The upstream weights are CC BY-NC-SA 4.0 and restricted to non-commercial use.

## Newsroom

The Financial Newsroom independently fetches optional NewsAPI, NewsData.io, configured general RSS/Atom (`RSS_FEEDS`), optional company investor-relations feeds (`IR_RSS_FEEDS`), and optional regulatory feeds (`REGULATORY_RSS_FEEDS`). NewsAPI and NewsData.io require server-side keys. NewsData.io requests use the `/api/1/news` endpoint and `X-ACCESS-KEY` authentication. Feed access, availability, attribution, and reuse terms vary by publisher. The app does not scrape publisher pages: full article text is shown only when the publisher feed supplies it; otherwise it labels the available text as a summary and links to the source.

News is filtered using financial terms and categories, deduplicated by canonical URL, and near-duplicate headlines are grouped where practical. The featured priority score uses recency, financial text relevance, and source metadata. It does not measure verification or factual importance. Source and provider status are displayed in the newsroom. Its in-memory feed and sentiment cache are cleared when the backend restarts.

Configure provider settings in the backend `.env`, never in frontend `VITE_*` variables. NewsAPI and NewsData.io plan limits apply. RSS terms remain publisher-specific. The optional IR and regulatory feed lists are explicit user configuration; they are not automatically discovered.

`GET /api/news/status` reports NewsData.io configuration, connection status, last HTTP status, sanitized provider message, request endpoint, and last successful fetch timestamp. NewsData.io retries 429 and 5xx responses up to two times, respecting `Retry-After` when present. API keys are never returned to the frontend.

## Company and market data

`POST /api/company/insights` (also `/api/news/insights`) resolves a company, returns only matching company news, and separately requests price bars and a latest quote. Search identities include Apple, Microsoft, and Reliance Industries; other names use provider search and require a selected candidate. A company news failure does not substitute general financial news.

US equities use Alpaca via `alpaca-py`. Set `ALPACA_API_KEY` and `ALPACA_SECRET_KEY`; `ALPACA_DATA_FEED=iex` is the default. Daily history uses `1Day`; supported intraday bars are `1Min`, `5Min`, `15Min`, and `1Hour`. IEX is venue-limited rather than consolidated US SIP coverage. Alpaca Basic historical bars may not include the latest 15 minutes; quote availability and feed entitlements depend on the account.

Indian equities use NSE's MCP services. Bhavcopy provides daily end-of-day history; CM Market currently provides quotes but did not expose intraday bars during verification. CM Market quotes are reported about 1–3 minutes behind trading. Unsupported operations produce an unavailable status instead of fabricated bars. Review the [NSE data usage policy](https://www.nseindia.com/static/market-data/nse-data-policy) and [NSE terms](https://www.nse.in/static/nse-terms-of-use) for restrictions on redistribution and use.

Stock responses include source, exchange, market, currency, interval, timestamp, and available delay/coverage metadata. Historical bars are cached for six hours, intraday bars for one minute, and quotes briefly. News/sentiment-to-return comparisons are descriptive correlations; association does not establish causation.

## Other details

- `GET /api/newsroom/feed`, `/categories`, `/sources`, and `/article/{article_id}` provide feed, filters, source metadata, and reading details; `POST /api/newsroom/refresh` starts an asynchronous refresh.
- MongoDB persistence is optional. Settings do not expose secret values.
- `.env` is ignored by Git. Keep credentials only in that server-side file.
- spaCy organization extraction does not confirm that an entity is publicly listed.
- The NLP Evaluation Lab reads `datasets/raw/Sentences_AllAgree.txt` (`sentence@label`, 2,264 labeled rows). Its Run evaluation action applies the fixed pretrained FinBERT model to a deterministic 20% test slice (454 rows), reports accuracy, per-class precision/recall/F1, and a confusion matrix, and performs no training.
- See [FUNCTIONALITY_AUDIT.md](docs/FUNCTIONALITY_AUDIT.md) for the tested feature matrix and dated live-provider results.
