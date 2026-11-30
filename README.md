# Financial News Intelligence & Stock Analysis

FinPulse is a React and FastAPI financial analytics application. The React workspace provides Home, Live Analysis, CSV Analysis, Stock Analysis, Model Lab, and Settings pages. Live articles, CSV imports, sentiment, historical stock prices, and model evaluation are exposed through FastAPI while preserving the existing ML/NLP modules.

The left navigation starts hidden. Use the `☰` control in the header or press **Alt+Shift+M** to slide it open or closed. The state is saved in the page URL (`?sidebar=open` or `?sidebar=closed`) and restored after reload.

## Windows setup

Use Python 3.12 for the single project environment. In VS Code, open the command palette, choose **Python: Select Interpreter**, then select `.venv\Scripts\python.exe`. `.vscode/settings.json` sets this interpreter by default.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Start the FastAPI backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

In a second terminal, start the React frontend:

```powershell
cd frontend
npm install
npm run dev
```
```

FinBERT runs on CPU by default. Its model is cached on first load, so that first load requires network access and several hundred megabytes of storage. Its upstream weights are CC BY-NC-SA 4.0 and restricted to non-commercial use.

Run the app tests with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The optional API can run in another terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

## News providers

Set `NEWS_PROVIDER=rss` or `NEWS_PROVIDER=newsapi` in `.env`. `RSS_FEEDS` accepts a comma, semicolon, or newline separated list. The example file includes CNBC and MarketWatch; feeds can fail due to publisher, network, or regional availability. The app reports fetch errors and does not insert sample articles. NewsAPI uses `https://newsapi.org/v2/everything` and the `NEWS_API_KEY` header; if NewsAPI is unavailable or returns no results, configured RSS feeds are tried.

The dashboard shows each article's publisher/source and whether it arrived through RSS or NewsAPI, with its original link and publication time when provided by the feed/API. URL and normalized-title deduplication runs before display. Refresh is manual by default. Settings can enable periodic refresh while Live Dashboard or Live Financial News is open.

## Sentiment and company detection

New live articles are classified with **ProsusAI/finbert**. Each prediction displays the model, top-class probability, and prediction time separately from the article-fetch time. The probability is uncalibrated. If FinBERT cannot load or infer, the app shows an error and does not substitute a fabricated label. TF-IDF + Logistic Regression remains available for CSV sample analysis and offline baseline evaluation.

spaCy `en_core_web_sm` extracts organizations from live articles. Organization detection is not proof that an entity is publicly listed. Company Analysis searches Yahoo Finance for equity candidates; users review the candidate and explicitly confirm a ticker association.

Financial PhraseBank training reads `datasets/raw/Sentences_AllAgree.txt`, removes duplicate records, and saves the TF-IDF pipeline and evaluation report under `artifacts/models/` and `reports/evaluation/`. Model Lab reports its held-out metrics, confusion matrix, and errors. FinBERT and TF-IDF can be compared on the same stratified split; this comparison is exploratory because FinBERT was fine-tuned on Financial PhraseBank and may have seen overlapping examples.

## Market history and direction estimates

Yahoo Finance daily historical bars are loaded with yfinance. Stock Analysis shows Open, High, Low, Close, daily close change, adjusted close, and the date of the latest returned bar. These are **historical daily data**, not live exchange quotes or intraday prices. No API key is needed. For example, enter `RELIANCE.NS`, `INFY.NS`, or `TCS.NS` in Stock Analysis.

The separate direction training script uses only adjusted price history, not Financial PhraseBank sentiment labels or news. It creates next-session labels, performs chronological train/validation/test splitting, excludes labels whose target date crosses a train/validation boundary, and compares Logistic Regression and Random Forest settings using validation only. The final test set is evaluated once. Direction estimates stay disabled unless the saved model was trained with this target-date split and its test accuracy exceeds the majority-class baseline. A model that does not beat the baseline is experimental and must not be described as reliable.

Train only when you can retrieve usable historical data from Yahoo Finance:

```powershell
.\.venv\Scripts\python.exe -m backend.training.stock_direction
```

The retrained holdout accuracy is 50.28%, below the majority baseline (51.24%); macro F1 is 0.502 versus the majority baseline's 0.339. The classifier is marked experimental and is not eligible to produce a direction estimate. A news-driven direction model would require a licensed historical news corpus with verified ticker mappings and publication-time alignment.

## Configuration and privacy

MongoDB persistence is optional. Configure `MONGODB_URI` to archive live article analyses and refresh history. Settings reports connection state without displaying the URI. `.env` is ignored by Git; do not commit it. Never paste secret values into logs or reports. CSV imports remain session-only.
