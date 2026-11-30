# Stock direction model

The direction output is a separate binary classifier: `UP` when the next trading
session's adjusted close is higher than the current session's close, otherwise
`DOWN`. It does not reuse Financial PhraseBank labels or the news sentiment
classifier. It is price-history-only and does not consume news.

## Training

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m backend.training.stock_direction
```

The command fetches five years of daily adjusted-close history for AAPL, MSFT,
AMZN, GOOGL, JPM, WMT, XOM, and NVDA from Yahoo Finance. It skips symbols for
which history is unavailable and records the symbols actually used. It creates
lagged returns, rolling volatility, and price-to-moving-average features.

Training, validation, and test windows are chronological, shared across symbols,
and split by session dates (70/15/15). A row's `target_date` is the next trading
session. Training and validation rows are purged when their target falls beyond
that partition's end date. Logistic Regression regularization and a bounded
Random Forest are compared on validation only. The selected model is refit on
train plus validation, and the newest test window is evaluated once. Results
are compared with a majority-class baseline.

Artifacts:

- `artifacts/models/stock_direction.joblib`
- `reports/evaluation/stock_direction.json`

## Limits

The target is one session ahead and ignores transaction costs, slippage, and
market-specific exchange calendars beyond the dates returned by Yahoo Finance.
There is no historical news set joined to prices, so this price-only model does
not claim news-to-price timestamp alignment. Raw model probabilities are not
calibrated. Stock Direction displays outputs only when the corrected report's
holdout beats the majority baseline in both accuracy and macro F1. The model is
not investment advice. A news-driven model still requires licensed historical
news with verified ticker associations and publication-time alignment.
