import { Link } from 'react-router-dom';
import { Activity, FileText, TrendingUp, Brain, ArrowRight } from 'lucide-react';
import MetricCard from '../components/common/MetricCard';

const features = [
  { to: '/live-analysis', title: 'Live Analysis', description: 'Fetch financial news and run FinBERT sentiment analysis.', icon: Activity },
  { to: '/csv-analysis', title: 'CSV Analysis', description: 'Upload article headlines for TF-IDF sentiment classification.', icon: FileText },
  { to: '/stock-analysis', title: 'Stock Analysis', description: 'Review historical OHLC and adjusted closing prices.', icon: TrendingUp },
  { to: '/model-lab', title: 'Model Lab', description: 'Inspect verified evaluation metrics and model limitations.', icon: Brain },
];

function Home() {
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

      <section className="metric-grid">
        <MetricCard title="Articles analyzed" value="0" subtitle="This session" />
        <MetricCard title="Companies identified" value="0" subtitle="No live scan yet" />
        <MetricCard title="Markets" value="Real-time access" subtitle="News fetch dependent" />
      </section>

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
