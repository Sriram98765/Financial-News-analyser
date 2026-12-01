import { Link } from 'react-router-dom';
import { Activity, FileText, TrendingUp, Brain, ArrowRight, RefreshCw, ExternalLink } from 'lucide-react';
import MetricCard from '../components/common/MetricCard';
import { useNewsData } from '../context/NewsDataContext';
import LoadingState from '../components/common/LoadingState';
import EmptyState from '../components/common/EmptyState';

const features = [
  { to: '/live-analysis', title: 'Live Analysis', description: 'Fetch financial news and run FinBERT sentiment analysis.', icon: Activity },
  { to: '/csv-analysis', title: 'CSV Analysis', description: 'Upload article headlines for TF-IDF sentiment classification.', icon: FileText },
  { to: '/stock-analysis', title: 'Stock Analysis', description: 'Review historical OHLC and adjusted closing prices.', icon: TrendingUp },
  { to: '/model-lab', title: 'Model Lab', description: 'Inspect verified evaluation metrics and model limitations.', icon: Brain },
];

function Home() {
  const { articles, predictions, provider, errors, loading, lastUpdated, refresh } = useNewsData();
  const counts = predictions.reduce((total, prediction) => {
    const label = prediction.label?.toLowerCase();
    if (Object.hasOwn(total, label)) total[label] += 1;
    return total;
  }, { positive: 0, negative: 0, neutral: 0 });
  const analyzed = Math.min(articles.length, predictions.length);
  return (
    <div className="home-page">
      <section className="hero-panel">
        <div>
          <span className="eyebrow">FINANCIAL INTELLIGENCE PLATFORM</span>
          <h2>Financial News. Market Insights. Smarter Analysis.</h2>
          <p>Research financial news, article tone, company mentions, and historical market context from one workspace.</p>
          <Link className="primary-action" to="/live-analysis">Start live analysis <ArrowRight size={16} /></Link>
        </div>
      </section>

      <div className="toolbar home-news-toolbar">
        <div><h2>Latest financial news</h2><p>Provider: {provider === 'newsapi' ? 'NewsAPI' : provider === 'rss fallback' ? 'RSS fallback' : provider === 'rss' ? 'RSS' : 'Loading'} · Last successful refresh: {lastUpdated ? lastUpdated.toLocaleString() : 'Not yet refreshed'}</p></div>
        <button className="primary-action" onClick={() => refresh()} disabled={loading}><RefreshCw size={16} /> {loading ? 'Refreshing…' : 'Refresh news'}</button>
      </div>
      {errors.length > 0 && <div className="error-banner">{errors.join(' ')}</div>}
      <section className="metric-grid">
        <MetricCard title="Articles analyzed" value={analyzed} subtitle="FinBERT analyzed" />
        <MetricCard title="Positive articles" value={counts.positive} subtitle="FinBERT sentiment" />
        <MetricCard title="Negative articles" value={counts.negative} subtitle="FinBERT sentiment" />
        <MetricCard title="Neutral articles" value={counts.neutral} subtitle="FinBERT sentiment" />
      </section>

      {loading && articles.length === 0 && <LoadingState message="Fetching financial news and analyzing sentiment…" />}
      {!loading && articles.length === 0 && <EmptyState title="No analyzed articles yet" description="Refresh to retrieve current financial news from the configured provider." />}
      {articles.length > 0 && <div className="article-list home-article-list">
        {articles.slice(0, 5).map((article, index) => {
          const prediction = predictions[index];
          return <article className="article-card" key={article.url || `${article.title}-${index}`}>
            <div><div className="article-meta"><span>{article.source || 'Source unavailable'}</span><span>{article.published_at ? new Date(article.published_at).toLocaleString() : 'Publication time unavailable'}</span></div>
              <h3>{article.title}</h3>
            </div>
            <div className="article-actions">
              {prediction && <span className={`sentiment-badge ${prediction.label?.toLowerCase()}`}>FinBERT {prediction.label} · {(prediction.score * 100).toFixed(1)}%</span>}
              {article.url && <a href={article.url} target="_blank" rel="noreferrer"><ExternalLink size={16} /> Source</a>}
            </div>
          </article>;
        })}
      </div>}

      <section>
        <div className="section-heading">
          <span>WORKSPACE</span>
          <h2>Analysis tools</h2>
        </div>
        <div className="feature-grid">
          {features.map(({ to, title, description, icon: Icon }) => (
            <Link key={to} className="feature-card" to={to}>
              <div className="feature-icon"><Icon size={20} /></div>
              <h3>{title}</h3>
              <p>{description}</p>
              <span className="feature-link">Open <ArrowRight size={14} /></span>
            </Link>
          ))}
        </div>
      </section>

      <aside className="disclaimer-banner">
        News sentiment describes article tone; it does not predict stock direction. Market history is historical data, not a live exchange quote.
      </aside>
    </div>
  );
}

export default Home;
