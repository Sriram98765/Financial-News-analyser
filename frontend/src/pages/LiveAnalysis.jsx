import { useMemo, useState } from 'react';
import { RefreshCw, ExternalLink } from 'lucide-react';
import { newsAPI, sentimentAPI } from '../services/api';
import LoadingState from '../components/common/LoadingState';
import EmptyState from '../components/common/EmptyState';

function LiveAnalysis() {
  const [articles, setArticles] = useState([]);
  const [predictions, setPredictions] = useState([]);
  const [provider, setProvider] = useState('');
  const [errors, setErrors] = useState([]);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState({ company: 'All', sentiment: 'All', source: 'All' });

  const refresh = async (selectedProvider = null) => {
    setLoading(true);
    setErrors([]);
    try {
      const news = await newsAPI.fetch(selectedProvider);
      setArticles(news.data.articles);
      setProvider(news.data.provider);
      setErrors(news.data.errors || []);
      if (news.data.articles.length) {
        const sentiment = await sentimentAPI.predict(news.data.articles.map((article) => article.title), 'finbert');
        setPredictions(sentiment.data.predictions);
      } else {
        setPredictions([]);
      }
    } catch (error) {
      setErrors([error.response?.data?.detail || 'Unable to load live headlines.']);
      setArticles([]);
      setPredictions([]);
    } finally {
      setLoading(false);
    }
  };

  const companies = useMemo(() => ['All', ...new Set(articles.map((article) => article.company).filter(Boolean))], [articles]);
  const sources = useMemo(() => ['All', ...new Set(articles.map((article) => article.source).filter(Boolean))], [articles]);
  const filtered = articles.filter((article, index) => {
    const label = predictions[index]?.label;
    return (filters.company === 'All' || article.company === filters.company)
      && (filters.source === 'All' || article.source === filters.source)
      && (filters.sentiment === 'All' || label === filters.sentiment);
  });

  return (
    <div>
      <div className="toolbar">
        <div>
          <h2>Live financial news</h2>
          <p>{provider ? `Provider: ${provider}` : 'Select Refresh headlines to fetch real articles.'}</p>
        </div>
        <div className="button-row">
          <button className="secondary-action" onClick={() => refresh('rss')} disabled={loading}>Refresh RSS</button>
          <button className="primary-action" onClick={() => refresh()} disabled={loading}><RefreshCw size={16} /> Refresh headlines</button>
        </div>
      </div>

      {errors.length > 0 && <div className="error-banner">{errors.join(' ')}</div>}
      {loading && <LoadingState message="Fetching articles and running sentiment analysis..." />}
      {!loading && articles.length === 0 && <EmptyState title="No live articles loaded" description="Use Refresh headlines or Refresh RSS to retrieve real financial news." />}

      {articles.length > 0 && (
        <>
          <div className="filter-grid">
            <label>Company<select value={filters.company} onChange={(event) => setFilters({ ...filters, company: event.target.value })}>{companies.map((value) => <option key={value}>{value}</option>)}</select></label>
            <label>Sentiment<select value={filters.sentiment} onChange={(event) => setFilters({ ...filters, sentiment: event.target.value })}>{['All', 'positive', 'neutral', 'negative'].map((value) => <option key={value}>{value}</option>)}</select></label>
            <label>Source<select value={filters.source} onChange={(event) => setFilters({ ...filters, source: event.target.value })}>{sources.map((value) => <option key={value}>{value}</option>)}</select></label>
          </div>
          <div className="article-list">
            {filtered.map((article) => {
              const originalIndex = articles.indexOf(article);
              const prediction = predictions[originalIndex];
              return (
                <article className="article-card" key={article.url || `${article.title}-${originalIndex}`}>
                  <div>
                    <div className="article-meta"><span>{article.source || 'Source unavailable'}</span><span>{article.provider || 'provider unavailable'}</span></div>
                    <h3>{article.title}</h3>
                    {article.content && <p>{article.content}</p>}
                  </div>
                  <div className="article-actions">
                    {prediction && <span className={`sentiment-badge ${prediction.label}`}>{prediction.label} · {(prediction.score * 100).toFixed(1)}%</span>}
                    {article.url && <a href={article.url} target="_blank" rel="noreferrer"><ExternalLink size={16} /> Source</a>}
                  </div>
                </article>
              );
            })}
          </div>
          <p className="model-note">FinBERT top-class probability is uncalibrated. Sentiment describes article tone, not a trading signal.</p>
        </>
      )}
    </div>
  );
}

export default LiveAnalysis;
