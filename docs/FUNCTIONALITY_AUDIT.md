# FinPulse functionality audit

Audit and live checks run on 10 December 2026. Live counts are a snapshot of that run and will vary with provider availability and feed contents. "Live" means a real provider request was made; unit tests are identified separately.

## Feature audit

| Feature | Status | Actual finding | Current state / limitation |
|---|---|---|---|
| News fetching | Partial | Live NewsAPI and configured RSS returned records in the prior audit. NewsData.io now replaces GDELT and requires a configured key for live verification. | Providers are isolated; IR and regulatory RSS are optional and currently unconfigured. NewsData.io now exposes sanitized HTTP diagnostics and limited retry handling. |
| Company search | Partial | Apple, Microsoft, and Reliance identities resolved. Other symbols depend on provider search and exchange metadata. | Ambiguous names require a selected candidate; arbitrary words are not treated as tickers. |
| FinBERT | Working with limits | The pinned model loaded and labeled three real fetched headline/description samples. All articles in the company checks received labels. | Newsroom inference runs asynchronously, in batches, and caches by content hash. A model failure leaves stories readable without labels. |
| Stock data | Working for tested feeds | Live Alpaca history, IEX quotes, and all four US intraday intervals returned data. NSE history and CM Market quotes returned data. | Exchange/venue limited. NSE intraday bars were not available. |
| Company Insights | Working with source limits | Live company-scoped results returned for all three targets, including prices and quotes after normal `.env` startup loading. | Provider failures are independent and shown as warnings. NewsData.io live status depends on its key. |
| Frontend navigation | Working | Sidebar has Overview, Financial Newsroom, Company Insights, and Settings. Article detail has its own route. | Legacy Live Analysis and Stock Analysis routes redirect; unknown routes return to Overview. CSV routes are removed. |
| Error handling | Partial | Provider unit tests cover NewsData.io failure isolation. | Refresh state and newsroom feed are process-local and clear on backend restart. |
| Database and caching | Partial | MongoDB remains optional. Stock bars, FinBERT predictions, and newsroom results use caches. | Newsroom storage and sentiment cache are in-process memory. |

## Live newsroom provider check

| Provider | Live status | Fetched | Financial/deduplicated contribution |
|---|---:|---:|---:|
| NewsAPI | OK | 99 | 51 |
| Financial RSS | OK | 40 | 23 |
| NewsData.io | Not verified after replacement | 0 | Requires `NEWSDATA_API_KEY` |
| Company IR RSS | Not configured | 0 | 0 |
| Regulatory RSS | Not configured | 0 | 0 |

NewsAPI and RSS contributed 74 grouped financial stories in this run. Counts vary with source responses. The NewsAPI account plan was not inspected, so account-specific delay/entitlements are unknown.

FinBERT was run directly on three real fetched headline/description samples and returned neutral, negative, and positive labels. The entire newsroom feed was not run through FinBERT as a single live batch. Company Insights labeled all articles returned in the company checks.

## Company Insights live checks

Project `.env` was loaded before market requests, matching normal `backend.main` startup. No key values were printed.

| Company | Ticker | Daily history | Quote source | Matched news / labeled | Observation |
|---|---|---:|---|---:|---|
| Apple | AAPL | 22 bars | Alpaca IEX | 12 / 12 | NewsAPI, RSS, and market requests succeeded in the prior live run. |
| Microsoft | MSFT | 22 bars | Alpaca IEX | 53 / 53 | NewsAPI, RSS, and market requests succeeded in the prior live run. |
| Reliance Industries | RELIANCE.NS | 22 bars | NSE CM Market MCP | 8 / 8 | NewsAPI, RSS, and NSE requests succeeded in the prior live run. |

## Verified interval and coverage

| Market/provider | Historical intervals | Intraday intervals | Live results and limits |
|---|---|---|---|
| US / Alpaca IEX | `1Day` | `1Min`, `5Min`, `15Min`, `1Hour` | Tested 24-hour window returned 401, 87, 33, and 9 bars, respectively. IEX is venue-only, not consolidated US SIP. Alpaca Basic historical access may omit the latest 15 minutes. Actual credentials returned live history and quotes. |
| India / NSE Bhavcopy + CM Market | `1Day` | None exposed | Bhavcopy is end-of-day data. CM Market quote is reported about 1 to 3 minutes behind trading. Live company checks returned 22 daily bars and a Reliance quote. Intraday requests fail explicitly; no bars are fabricated. |

Both providers accept daily history only at `1Day`.

NSE MCP discovery returned 25 Bhavcopy tools and 18 CM Market tools:

- **Bhavcopy:** `get_top_by_volume`, `get_top_movers`, `nse_lookup_symbol`, `get_market_mood`, `force_gc`, `get_index_valuation`, `get_market_breadth`, `get_corporate_actions`, `get_index_movers`, `compare_indices`, `get_ltp_by_date`, `get_bulk_quote`, `get_volume_analysis`, `get_stock_history`, `get_index_snapshot`, `get_volatility`, `get_price_performance`, `search_symbols`, `get_stock_vs_index`, `compare_stocks`, `get_index_history`, `get_cache_status`, `moving_average`, `get_52_week_high_low`, `get_index_performance`.
- **CM Market:** `cm_get_live_market_data`, `cm_get_equity_stocks`, `nse_get_losers`, `cm_get_call_auction_stocks`, `cm_get_bond_stocks`, `cm_get_live_gainers`, `nse_get_gainers`, `cm_get_data_status`, `cm_get_stock_quote`, `cm_get_closing_bell`, `cm_get_index_quote`, `cm_get_open_bell`, `cm_get_sme_stocks`, `cm_get_market_wrap`, `cm_get_live_losers`, `cm_get_live_indices`, `nse_get_market_movers`, `cm_get_allstocks_status`.

`get_stock_history` and `search_symbols` were used from Bhavcopy; `cm_get_stock_quote` was used from CM Market. The current CM tool list exposed no intraday-bar operation.

## Tests and build

- Backend: `python -m unittest discover -s tests` - 58 tests passed.
- Frontend: `npm run build` - passed. Vite emitted a bundle-size warning for the 665 kB minified JavaScript chunk.
- Live checks above are separate from mocked/unit tests. NewsData.io was not live-verified after this provider replacement because a fresh usable key was not established in this turn.
- There is no browser-based UI/E2E suite configured. Route rendering, visual responsiveness, and button interactions were build-checked but not automated in a browser.

The Alpaca history integration originally passed an unsupported `handle_pagination` keyword to `alpaca-py` 0.45.0. A live Microsoft request exposed the mismatch. The adapter now uses SDK built-in pagination and returned live IEX history for Apple, Microsoft, and the supported US intraday intervals. Company Insights previously showed historical data only; it now requests quote and intraday data independently and reports unsupported operations as warnings.

## CSV removal and file inventory

CSV upload endpoints, article-ingestion service, page/model, and upload-only `python-multipart` dependency were removed after searching for other consumers. No fixture or hardcoded headlines were added; publisher-feed text is used as provided and article pages are not scraped.

Created: `backend/api/routes/newsroom.py`, `backend/services/newsroom.py`, `backend/services/stock_providers/{__init__.py,alpaca_provider.py,base.py,cache.py,normalizer.py,nse_provider.py,stock_router.py}`, `frontend/src/pages/CompanyInsights.jsx`, `frontend/src/pages/FinancialNewsroom.jsx`, `tests/test_company_insights.py`, `tests/test_newsroom.py`, `tests/test_stock_providers.py`, and this audit document.

Modified: `.env.example`, `README.md`, `backend/api/routes/news.py`, `backend/api/routes/sentiment.py`, `backend/api/routes/settings.py`, `backend/api/routes/stocks.py`, `backend/main.py`, `backend/models/article.py`, `backend/services/news.py`, `backend/services/stocks.py`, `frontend/src/App.jsx`, `frontend/src/components/layout/Header.jsx`, `frontend/src/components/layout/Sidebar.jsx`, `frontend/src/index.css`, `frontend/src/pages/Home.jsx`, `frontend/src/pages/Settings.jsx`, `frontend/src/services/api.js`, `requirements.txt`, `tests/test_finbert.py`, `tests/test_news.py`, `tests/test_stock_api.py`, and `tests/test_stocks.py`.

Removed for CSV: `backend/api/articles.py`, `backend/api/routes/csv_analysis.py`, `backend/services/article_ingestion.py`, `frontend/src/pages/CSVAnalysis.jsx`, and `tests/test_article_ingestion.py`. Also removed unreferenced `frontend/src/context/NewsDataContext.jsx`, `frontend/src/pages/LiveAnalysis.jsx`, and `frontend/src/pages/StockAnalysis.jsx`.

Other deletions already present in the workspace from earlier model-cleanup work: `MIGRATION_REPORT.md`; `artifacts/models/{stock_direction.joblib,stock_direction_pre_target_date.joblib,tfidf_logistic.joblib}`; `backend/api/routes/models.py`; `backend/evaluation/sentiment.py`; `backend/nlp/sentiment.py`; `backend/training/{sentiment.py,stock_direction.py}`; `datasets/direction/README.md`; `frontend/src/components/common/StatusBadge.jsx`; `frontend/src/pages/ModelLab.jsx`; `reports/evaluation/{sentiment_model_comparison.json,stock_direction.json,stock_direction_pre_target_date.json,tfidf_logistic.json}`; and `tests/{test_sentiment.py,test_stock_direction.py}`.

## Remaining limits

- NewsData.io requires `NEWSDATA_API_KEY`; its live availability was not verified after replacement in this turn.
- IR/regulatory feeds require operator-supplied RSS/Atom URLs; automatic discovery is not implemented.
- The NewsAPI plan and account-specific delays were not inspected.
- Newsroom storage and duplicate/sentiment caches are process-local and lost on restart.
- Related coverage links indicate similar reporting, not independent verification. No claim-level fact-checking or verification badge is implemented.
- Alpaca IEX and NSE data are exchange-limited; this application is not a consolidated-market feed or trading system.
- The supplied labeled corpus is now wired into NLP Evaluation Lab. The actual held-out run used 454 rows and produced 96.70% accuracy; negative F1 93.02%, neutral F1 97.79%, and positive F1 96.17%. These are pretrained FinBERT inference results on the deterministic slice, not trained-model performance or learning curves.
- `yfinance` is absent from application code and `requirements.txt`; the configured stock integrations use Alpaca and NSE MCP.
