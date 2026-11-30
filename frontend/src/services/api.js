import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

export const newsAPI = {
  fetch: (provider = null) => api.post('/api/news/fetch', { provider }),
  status: () => api.get('/api/news/status'),
};

export const sentimentAPI = {
  predict: (texts, model = 'finbert') =>
    api.post('/api/sentiment/predict', { texts, model }),
};

export const csvAPI = {
  upload: (file) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/api/csv/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
};

export const stocksAPI = {
  history: (ticker, period = '1y', start, end) =>
    api.post('/api/stocks/history', { ticker, period, start, end }),
  search: (query) => api.post('/api/stocks/search', { query }),
  direction: (ticker) => api.post('/api/stocks/direction', { query: ticker }),
};

export const modelsAPI = {
  status: () => api.get('/api/models/status'),
  load: (model) => api.post('/api/models/load', { model }),
  baselineReport: () => api.get('/api/models/baseline-report'),
  directionReport: () => api.get('/api/models/direction-report'),
  phrasebankStats: () => api.get('/api/models/phrasebank-stats'),
  compare: () => api.post('/api/models/compare'),
  comparisonReport: () => api.get('/api/models/comparison-report'),
};

export const healthAPI = {
  check: () => api.get('/api/health'),
};

export const settingsAPI = {
  get: () => api.get('/api/settings'),
};

export default api;
