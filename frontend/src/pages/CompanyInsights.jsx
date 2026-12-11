import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Search, ExternalLink } from 'lucide-react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { newsAPI, historyAPI } from '../services/api';
import EmptyState from '../components/common/EmptyState';

function CompanyInsights() {
  const [company, setCompany] = useState('');
  const [ticker, setTicker] = useState('');
  const [period, setPeriod] = useState('6mo');
  const [chartMode, setChartMode] = useState('historical');
  const [interval, setInterval] = useState('5Min');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [sentimentFilter, setSentimentFilter] = useState('all');
  const [newsStart, setNewsStart] = useState('');
  const [newsEnd, setNewsEnd] = useState('');
  const [searchParams] = useSearchParams();

  useEffect(() => {
    const initial = searchParams.get('company');
    if (initial && initial !== company) setCompany(initial);
  }, [searchParams]);

  const search = async (event) => {
    event.preventDefault();
    if (!company.trim()) return;
    setLoading(true); setError('');
    try {
      const response = await newsAPI.insights({ company: company.trim(), ticker: ticker || null, period, start: start || null, end: end || null, chart_mode: chartMode, interval });
      setData(response.data);
      historyAPI.save({ analysis_type: 'company_insights', company_name: response.data.company?.name || company.trim(), ticker: response.data.ticker, search_query: company.trim(), sentiment_summary: Object.entries(response.data.sentiment_summary || {}).map(([key, value]) => `${key}: ${value}`).join(', '), article_count: (response.data.articles || []).length }).catch(() => {});
    } catch (err) {
      setData(null); setError(err.response?.data?.detail || 'Company insights could not be loaded.');
    } finally { setLoading(false); }
  };

  const counts = (data?.articles || []).reduce((acc, article) => {
    if (article.sentiment) acc[article.sentiment] = (acc[article.sentiment] || 0) + 1;
    return acc;
  }, {});
  const prices = data?.prices || [];
  const visibleArticles = (data?.news || data?.articles || []).filter((article) => {
    if (sentimentFilter !== 'all' && article.sentiment !== sentimentFilter) return false;
    const day = article.published_at?.slice(0, 10);
    if (newsStart && (!day || day < newsStart)) return false;
    if (newsEnd && (!day || day > newsEnd)) return false;
    return true;
  });
  const first = prices.find((row) => row.close != null)?.close;
  const last = [...prices].reverse().find((row) => row.close != null)?.close;
  const periodChange = first && last ? ((last - first) / first) * 100 : null;

  return <div className="company-page">
    <div className="toolbar"><div><h2>Company Insights</h2><p>Explore news tone alongside historical daily prices. Sentiment is not a price forecast.</p></div></div>
    <form className="company-command" onSubmit={search}>
      <label>Company or ticker<input value={company} onChange={(e) => setCompany(e.target.value)} placeholder="Apple or AAPL" /></label>
      <label>Confirmed ticker (optional)<input value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())} placeholder="AAPL" /></label>
      <label>Chart<select value={chartMode} onChange={(e) => setChartMode(e.target.value)}><option value="historical">Historical daily</option><option value="intraday">Intraday</option></select></label>
      {chartMode === 'historical' ? <label>Price range<select value={period} onChange={(e) => setPeriod(e.target.value)}>{['1mo','3mo','6mo','1y','2y','5y'].map((value) => <option key={value}>{value}</option>)}</select></label> : <label>Interval<select value={interval} onChange={(e) => setInterval(e.target.value)}>{['1Min','5Min','15Min','1Hour'].map((value) => <option key={value}>{value}</option>)}</select></label>}
      <label>Start date<input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
      <label>End date<input type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
      <button className="primary-action" disabled={loading}><Search size={16}/>{loading ? 'Loading…' : 'Explore'}</button>
    </form>
    {error && <div className="error-banner">{error}</div>}
    {!data && !error && <EmptyState title="Search for a company" description="Choose a company or ticker to load news and historical market context." />}
    {data && <>
      {data.warnings?.length > 0 && <div className="warning-banner">{data.warnings.join(' ')}</div>}
      {data.sources?.length > 0 && <p className="model-note">Sources: {data.sources.map((source) => `${source.source} (${source.status}, ${source.article_count})`).join(' · ')}</p>}
      <div className="toolbar"><div><h2>{data.company?.name || data.company}{data.company?.ticker || data.ticker ? ` · ${data.company?.ticker || data.ticker}` : ''}</h2><p>Company scoped news · Updated {new Date(data.last_updated || data.fetched_at).toLocaleString()}</p></div></div>
      {data.candidates?.length > 0 && !data.ticker && <div className="table-wrap"><table><thead><tr><th>Candidate</th><th>Exchange</th><th>Action</th></tr></thead><tbody>{data.candidates.map((item) => <tr key={item.symbol}><td>{item.name} ({item.symbol})</td><td>{item.exchange}</td><td><button className="secondary-action" onClick={() => setTicker(item.symbol)}>Use ticker</button></td></tr>)}</tbody></table></div>}
      {data.ticker && <>
        <div className="metric-grid company-metrics">
          <div className="metric-card"><span>{chartMode === 'historical' ? 'Latest close (historical)' : 'Latest interval close'}</span><strong>{prices.at(-1)?.close?.toLocaleString(undefined,{maximumFractionDigits:2}) ?? 'Unavailable'}</strong></div>
          <div className="metric-card"><span>Latest daily change</span><strong>{prices.at(-1)?.daily_change_pct == null ? 'Unavailable' : `${prices.at(-1).daily_change_pct.toFixed(2)}%`}</strong></div>
          <div className="metric-card"><span>Period change</span><strong>{periodChange == null ? 'Unavailable' : `${periodChange.toFixed(2)}%`}</strong></div>
          <div className="metric-card"><span>Relevant articles</span><strong>{(data.news || data.articles).length}</strong></div>
        </div>
        <section className="chart-card"><div className="section-heading"><span>{data.stock_metadata?.source || 'Market data'}</span><h2>{chartMode === 'historical' ? 'Historical daily close' : `Intraday close · ${data.interval}`}</h2></div>{data.stock_metadata?.delay_status && <p className="model-note">{data.stock_metadata.delay_status}{data.stock_metadata.feed_coverage ? ` ${data.stock_metadata.feed_coverage}` : ''}</p>}<div className="chart-height"><ResponsiveContainer width="100%" height="100%"><LineChart data={prices}><CartesianGrid stroke="#374151" strokeDasharray="3 3"/><XAxis dataKey={chartMode === 'historical' ? 'date' : 'timestamp'} minTickGap={40}/><YAxis domain={['auto','auto']}/><Tooltip/><Line dataKey="close" stroke="#3B82F6" dot={false}/></LineChart></ResponsiveContainer></div></section>
        <section className="metric-grid quote-grid"><div className="metric-card"><span>Latest provider quote</span><strong>{data.quote?.values?.last_price != null ? `${data.quote.values.last_price} ${data.quote.currency}` : data.quote?.values?.trade_price != null ? `${data.quote.values.trade_price} ${data.quote.currency}` : 'Unavailable'}</strong></div><div className="metric-card"><span>Quote source</span><strong>{data.quote?.source || 'Unavailable'}</strong></div><div className="metric-card"><span>Quote / trade time</span><strong>{(data.quote?.values?.trade_timestamp || data.quote?.values?.updated_at || data.quote?.timestamp) ? new Date(data.quote.values?.trade_timestamp || data.quote.values?.updated_at || data.quote.timestamp).toLocaleTimeString() : 'Unavailable'}</strong></div><div className="metric-card"><span>Coverage</span><strong>{data.quote?.feed_coverage || data.stock_metadata?.feed_coverage || 'Provider metadata unavailable'}</strong></div></section>
        {data.quote?.delay_status && <p className="model-note">Quote timing and coverage: {data.quote.delay_status}{data.quote.feed_coverage ? ` ${data.quote.feed_coverage}` : ''}</p>}
        <div className="metric-grid"><div className="metric-card"><span>Positive</span><strong>{counts.positive || 0}</strong></div><div className="metric-card"><span>Neutral</span><strong>{counts.neutral || 0}</strong></div><div className="metric-card"><span>Negative</span><strong>{counts.negative || 0}</strong></div><div className="metric-card"><span>Sentiment method</span><strong>FinBERT</strong></div></div>
        <section className="info-banner"><strong>Sentiment and return comparison</strong><span>{data.comparison?.correlation == null ? 'Correlation unavailable' : `Pearson correlation: ${data.comparison.correlation.toFixed(3)}`} · {data.comparison?.sample_size || 0} matching dates</span><span>{data.comparison?.warning}</span></section>
        {data.sentiment?.length > 0 && <section className="chart-card"><div className="section-heading"><span>FINBERT ARTICLE TONE</span><h2>Daily sentiment trend</h2></div><p className="model-note">Daily mean sentiment ranges from −1 (negative) to +1 (positive); it is descriptive tone, not a forecast.</p><div className="chart-height"><ResponsiveContainer width="100%" height="100%"><LineChart data={data.sentiment}><CartesianGrid stroke="#374151" strokeDasharray="3 3"/><XAxis dataKey="date" minTickGap={40}/><YAxis domain={[-1,1]}/><Tooltip/><Line dataKey="average_sentiment" stroke="#A78BFA" dot={false}/></LineChart></ResponsiveContainer></div></section>}
        <section className="company-news-section"><div className="section-heading"><span>COMPANY NEWS</span><h2>Matched articles</h2></div>
          <div className="stock-search"><label>Sentiment<select value={sentimentFilter} onChange={(e) => setSentimentFilter(e.target.value)}><option value="all">All sentiment</option><option value="positive">Positive</option><option value="neutral">Neutral</option><option value="negative">Negative</option></select></label><label>Published after<input type="date" value={newsStart} onChange={(e) => setNewsStart(e.target.value)} /></label><label>Published before<input type="date" value={newsEnd} onChange={(e) => setNewsEnd(e.target.value)} /></label></div>
          {(data.news || data.articles).length === 0 ? <EmptyState title="No matching company news found" description="No relevant articles were returned. General market news is not substituted."/> : visibleArticles.length === 0 ? <EmptyState title="No articles match these filters" description="Change the sentiment or publication date filters."/> : <div className="article-list">{visibleArticles.map((article,index) => <article className="article-card" key={article.url || `${article.title}-${index}`}><div><div className="article-meta"><span>{article.source || 'Source unavailable'}</span><span>{article.published_at ? new Date(article.published_at).toLocaleString() : 'Publication time unavailable'}</span></div><h3>{article.title}</h3>{article.content && <p>{article.content}</p>}<small>{article.relevance_reason}</small></div><div className="article-actions">{article.sentiment && <span className={`sentiment-badge ${article.sentiment}`}>FinBERT {article.sentiment} · {(article.sentiment_score * 100).toFixed(1)}%</span>}{article.url && <a href={article.url} target="_blank" rel="noreferrer">Source <ExternalLink size={15}/></a>}</div></article>)}</div>}
        </section>
        <section className="info-banner"><strong>News credibility & evidence</strong><span>Unverified / insufficient evidence. This page does not currently perform claim-level fact-check matching. FinBERT sentiment does not determine truthfulness.</span></section>
        <aside className="disclaimer-banner">Historical daily market data, not live quotes. Sentiment score is an uncalibrated measure of article tone, not truth or price movement probability. Association does not establish causation.</aside>
      </>}
    </>}
  </div>;
}

export default CompanyInsights;
