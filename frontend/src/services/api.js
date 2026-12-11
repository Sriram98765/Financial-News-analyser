import axios from 'axios';

const configuredApi = import.meta.env.VITE_API_URL;
const browserHost = typeof window !== 'undefined' ? window.location.hostname : 'localhost';
const isLocalApi = !configuredApi || configuredApi.includes('localhost') || configuredApi.includes('127.0.0.1');
const API_BASE = isLocalApi
  ? `${typeof window !== 'undefined' ? window.location.protocol : 'http:'}//${browserHost}:8000`
  : configuredApi;

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
  withCredentials: true,
});

api.interceptors.request.use((config) => {
  const csrf = document.cookie.split('; ').find((item) => item.startsWith('finpulse_csrf='))?.split('=')[1];
  if (csrf) config.headers['X-CSRF-Token'] = csrf;
  return config;
});

api.interceptors.response.use((response) => response, (error) => {
  if (error.response?.status === 401) window.dispatchEvent(new Event('finpulse:unauthorized'));
  return Promise.reject(error);
});

export const authAPI = {
  register: (payload) => api.post('/api/auth/register', payload),
  login: (payload) => api.post('/api/auth/login', payload),
  me: () => api.get('/api/auth/me'),
  logout: () => api.post('/api/auth/logout'),
};

export const historyAPI = {
  list: (params = {}) => api.get('/api/history', { params }),
  save: (payload) => api.post('/api/history', payload),
  get: (id) => api.get(`/api/history/${id}`),
  remove: (id) => api.delete(`/api/history/${id}`),
  clear: () => api.delete('/api/history'),
};

export const chatAPI = {
  send: (payload) => api.post('/api/chat/message', payload),
  conversations: () => api.get('/api/chat/conversations'),
  conversation: (id) => api.get(`/api/chat/conversations/${id}`),
  remove: (id) => api.delete(`/api/chat/conversations/${id}`),
  clear: () => api.delete('/api/chat/conversations'),
};

export const nlpAPI = {
  analyze: (payload) => api.post('/api/nlp/analyze', payload),
  summarize: (payload) => api.post('/api/nlp/summarize', payload),
  similarity: (payload) => api.post('/api/nlp/duplicate-similarity', payload),
  evaluation: () => api.get('/api/nlp/evaluation'),
  runEvaluation: () => api.post('/api/nlp/evaluation/run'),
};

export const newsAPI = {
  fetch: (provider = null) => api.post('/api/news/fetch', { provider }),
  status: () => api.get('/api/news/status'),
  insights: (params) => api.post('/api/company/insights', params),
};

export const newsroomAPI = {
  feed: (params = {}) => api.get('/api/newsroom/feed', { params }),
  categories: () => api.get('/api/newsroom/categories'),
  sources: () => api.get('/api/newsroom/sources'),
  article: (articleId) => api.get(`/api/newsroom/article/${articleId}`),
  refresh: () => api.post('/api/newsroom/refresh'),
};

export const sentimentAPI = {
  predict: (texts) => api.post('/api/sentiment/predict', { texts }),
};

export const stocksAPI = {
  history: (ticker, period = '1y', start, end, market = 'US') =>
    api.post('/api/stocks/history', { ticker, period, start, end, market }),
  intraday: (params) => api.post('/api/stocks/intraday', params),
  quote: (ticker, market = 'US') => api.post('/api/stocks/quote', { ticker, market }),
  search: (query, market = null) => api.post('/api/stocks/search', { query, market }),
};


export const healthAPI = {
  check: () => api.get('/api/health'),
};

export const settingsAPI = {
  get: () => api.get('/api/settings'),
};

export default api;
