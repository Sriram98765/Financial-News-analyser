import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { newsAPI, sentimentAPI } from '../services/api';

const NewsDataContext = createContext(null);

export function NewsDataProvider({ children }) {
  const [articles, setArticles] = useState([]);
  const [predictions, setPredictions] = useState([]);
  const [provider, setProvider] = useState('');
  const [errors, setErrors] = useState([]);
  const [loading, setLoading] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);

  const refresh = useCallback(async (selectedProvider = null) => {
    setLoading(true);
    setErrors([]);
    try {
      const news = await newsAPI.fetch(selectedProvider);
      const nextArticles = news.data.articles || [];
      const sentiment = nextArticles.length
        ? await sentimentAPI.predict(nextArticles.map((article) => article.title), 'finbert')
        : { data: { predictions: [] } };
      setArticles(nextArticles);
      setPredictions(sentiment.data.predictions || []);
      setProvider(news.data.provider || '');
      setErrors(news.data.errors || []);
      setLastUpdated(new Date());
    } catch (error) {
      setErrors([error.response?.data?.detail || 'Unable to load live headlines or analyze sentiment.']);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const interval = window.setInterval(() => refresh(), 5 * 60 * 1000);
    return () => window.clearInterval(interval);
  }, [refresh]);

  const value = useMemo(() => ({ articles, predictions, provider, errors, loading, lastUpdated, refresh }),
    [articles, predictions, provider, errors, loading, lastUpdated, refresh]);
  return <NewsDataContext.Provider value={value}>{children}</NewsDataContext.Provider>;
}

export function useNewsData() {
  const context = useContext(NewsDataContext);
  if (!context) throw new Error('useNewsData must be used within NewsDataProvider');
  return context;
}
