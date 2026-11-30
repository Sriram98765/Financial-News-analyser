# FinPulse Migration Report

## Files preserved

- Existing ML/NLP modules under `backend/nlp/`
- Training and evaluation modules under `backend/training/` and `backend/evaluation/`
- News, stock, article-ingestion, and MongoDB services under `backend/services/` and `backend/database/`
- Trained model artifacts under `artifacts/models/`
- Evaluation reports under `reports/evaluation/`
- Financial PhraseBank dataset under `datasets/raw/`
- Existing service and domain tests, except obsolete Streamlit UI tests

## Files migrated

- `app.py` Streamlit implementation replaced by React routes and pages
- `backend/main.py` expanded to mount FastAPI health, news, sentiment, CSV, stocks, models, and settings routes
- Frontend layout components migrated to the full-width dark FinPulse design

## Files replaced

- Streamlit dashboard entry point was removed
- Streamlit-specific navigation and session UI were replaced with React Router and page components

## Files that can be deleted

- Obsolete Streamlit entry point and Streamlit UI tests
- Streamlit and Plotly dependencies are no longer required

## New files

- FastAPI route modules under `backend/api/routes/`
- React pages under `frontend/src/pages/`
- Full-width React layout and dark dashboard styles

## Existing functionality preserved

- RSS and NewsAPI article retrieval
- URL and normalized-title deduplication
- FinBERT sentiment predictions
- TF-IDF baseline sentiment analysis
- spaCy entity extraction modules
- CSV article parsing
- Yahoo Finance historical price retrieval
- Price-only stock direction evaluation
- Optional MongoDB persistence
- Verification that no sentiment or direction estimate is fabricated
