import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ExternalLink, RefreshCw, Search, ArrowLeft, ChevronLeft, ChevronRight, Clock3, BookOpen } from 'lucide-react';
import { newsroomAPI } from '../services/api';
import EmptyState from '../components/common/EmptyState';
import LoadingState from '../components/common/LoadingState';

const PAGE_SIZE = 20;

function sentimentText(status) {
  if (status === 'pending' || status === 'analyzing') return 'FinBERT analysis pending';
  if (status === 'unavailable') return 'FinBERT unavailable';
  return 'FinBERT analysis';
}

function ArticleCard({ article, featured = false, onOpen }) {
  const label = article.sentiment?.toLowerCase();
  return <article className={`newsroom-row ${featured ? 'newsroom-featured' : ''}`}>
    <div className="newsroom-card-main">
      <div className="newsroom-meta"><span>{article.source || 'Publisher unavailable'}</span><span>{article.published_at ? new Date(article.published_at).toLocaleString() : 'Publication time unavailable'}</span></div>
      <button className="newsroom-headline" onClick={() => onOpen(article.article_id)}>{article.title}</button>
      {article.content && <p>{article.content}</p>}
      <div className="newsroom-tags">{article.categories?.filter((item) => item !== 'Top Financial News').slice(0, 2).map((item) => <span key={item}>{item}</span>)}{article.related_companies?.slice(0, 2).map((item) => <span className="company-tag" key={item}>{item}</span>)}</div>
    </div>
    <div className="newsroom-card-side">
      {label ? <span className={`sentiment-badge ${label}`}>{label} · {article.sentiment_score == null ? '' : `${(article.sentiment_score * 100).toFixed(1)}%`}</span> : <span className="sentiment-pending">{sentimentText(article.sentiment_status)}</span>}
      <button className="text-action" onClick={() => onOpen(article.article_id)}><BookOpen size={15} /> Read</button>
      {article.url && <a className="text-action" href={article.url} target="_blank" rel="noreferrer">Publisher <ExternalLink size={14} /></a>}
    </div>
  </article>;
}

function ArticleReader({ articleId, onClose }) {
  const [article, setArticle] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    newsroomAPI.article(articleId).then((response) => { if (active) setArticle(response.data); })
      .catch((err) => { if (active) setError(err.response?.data?.detail || 'Article details could not be loaded.'); });
    return () => { active = false; };
  }, [articleId]);
  if (error) return <section className="reader-panel"><button className="text-action" onClick={onClose}><ArrowLeft size={16} /> Back to newsroom</button><div className="error-banner">{error}</div></section>;
  if (!article) return <section className="reader-panel"><LoadingState message="Opening article…" /></section>;
  const label = article.sentiment?.toLowerCase();
  return <article className="reader-panel">
    <button className="text-action" onClick={onClose}><ArrowLeft size={16} /> Back to newsroom</button>
    <div className="reader-meta"><span>{article.source || 'Publisher unavailable'}</span><span>{article.published_at ? new Date(article.published_at).toLocaleString() : 'Publication time unavailable'}</span>{article.author && <span>By {article.author}</span>}</div>
    <h1>{article.title}</h1>
    <div className="reader-tags">{article.categories?.map((item) => <span key={item}>{item}</span>)}{article.related_companies?.map((item) => <span className="company-tag" key={item}>{item}</span>)}</div>
    {label && <div className="reader-sentiment"><span className={`sentiment-badge ${label}`}>FinBERT {label} · {(article.sentiment_score * 100).toFixed(1)}%</span><small>Model-generated tone analysis; it does not assess truthfulness or predict prices.</small></div>}
    {article.reading_content ? <div className="reader-content">{article.reading_content.split(/\n{2,}/).map((paragraph, index) => <p key={index}>{paragraph}</p>)}</div> : <p className="reader-notice">The publisher did not provide article text in its feed. The available summary is shown above; read the full article on the publisher’s website.</p>}
    {article.content && article.full_content_available && <details className="reader-summary"><summary>Publisher summary</summary><p>{article.content}</p></details>}
    {article.url && <a className="primary-action" href={article.url} target="_blank" rel="noreferrer">Continue at publisher <ExternalLink size={15} /></a>}
    {article.related_coverage?.length > 1 && <section className="reader-related"><h2>Related coverage</h2><p>These sources have similar headlines. This is source context, not independent verification.</p>{article.related_coverage.map((item) => <a key={`${item.source}-${item.url}`} href={item.url} target="_blank" rel="noreferrer">{item.source}<ExternalLink size={14} /></a>)}</section>}
    {article.related_articles?.length > 0 && <section className="reader-related"><h2>More financial coverage</h2>{article.related_articles.map((item) => <Link key={item.article_id} to={`/newsroom/article/${item.article_id}`} onClick={onClose}>{item.title}</Link>)}</section>}
  </article>;
}

function FinancialNewsroom() {
  const navigate = useNavigate();
  const { articleId } = useParams();
  const [filters, setFilters] = useState({ category: '', source: '', sentiment: '', date_from: '', date_to: '', sort: 'relevance', q: '' });
  const [queryDraft, setQueryDraft] = useState('');
  const [page, setPage] = useState(1);
  const [feed, setFeed] = useState(null);
  const [categories, setCategories] = useState([]);
  const [sources, setSources] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');

  const loadFeed = useCallback(async (nextPage = page) => {
    try {
      const params = { page: nextPage, page_size: PAGE_SIZE, sort: filters.sort };
      Object.entries(filters).forEach(([key, value]) => { if (value) params[key] = value; });
      const response = await newsroomAPI.feed(params);
      setFeed(response.data);
      setError('');
    } catch (err) {
      setError(err.response?.data?.detail || 'The newsroom feed could not be loaded.');
    } finally { setLoading(false); }
  }, [filters, page]);

  const loadFacets = useCallback(async () => {
    const results = await Promise.allSettled([newsroomAPI.categories(), newsroomAPI.sources()]);
    if (results[0].status === 'fulfilled') setCategories(results[0].value.data.categories || []);
    if (results[1].status === 'fulfilled') setSources(results[1].value.data.publishers || []);
  }, []);

  useEffect(() => { loadFeed(); }, [loadFeed]);
  useEffect(() => { loadFacets(); }, [loadFacets]);

  const refresh = useCallback(async () => {
    setRefreshing(true);
    setError('');
    try {
      await newsroomAPI.refresh();
      for (let attempt = 0; attempt < 75; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 1200));
        const params = { page, page_size: PAGE_SIZE, sort: filters.sort };
        Object.entries(filters).forEach(([key, value]) => { if (value) params[key] = value; });
        const response = await newsroomAPI.feed(params);
        setFeed(response.data);
        if (!['fetching', 'analyzing'].includes(response.data.refresh_status) && !['pending', 'analyzing'].includes(response.data.sentiment_status)) break;
      }
      await Promise.all([loadFeed(), loadFacets()]);
    } catch (err) {
      setError(err.response?.data?.detail || 'Refresh could not be started.');
    } finally { setRefreshing(false); }
  }, [filters, page, loadFeed, loadFacets]);

  useEffect(() => {
    if (feed && feed.refresh_status === 'idle' && !feed.fetched_at && !refreshing) refresh();
  }, [feed, refreshing, refresh]);

  const articles = feed?.items || [];
  const featured = articles[0];
  const visible = useMemo(() => featured ? articles.filter((item) => item.article_id !== featured.article_id) : articles, [articles, featured]);
  const totalPages = Math.max(1, Math.ceil((feed?.total || 0) / PAGE_SIZE));
  const statusByProvider = feed?.provider_status || [];

  const openArticle = (id) => navigate(`/newsroom/article/${id}`);
  const submitSearch = (event) => {
    event.preventDefault(); setPage(1); setFilters((current) => ({ ...current, q: queryDraft.trim() }));
  };

  return <div className="newsroom-page">
    {articleId ? <ArticleReader articleId={articleId} onClose={() => navigate('/newsroom')} /> : <>
      <header className="newsroom-header">
        <div><span className="eyebrow">MARKETS · ECONOMY · COMPANIES</span><h1>Financial Newsroom</h1><p>Financial developments from publishers, market feeds, and configured company and regulatory sources.</p></div>
        <button className="secondary-action" onClick={refresh} disabled={refreshing}><RefreshCw size={16} className={refreshing ? 'spin-icon' : ''} />{refreshing ? 'Refreshing' : 'Refresh'}</button>
      </header>
      <div className="newsroom-toolbar">
        <form className="newsroom-search" onSubmit={submitSearch}><Search size={17} /><input value={queryDraft} onChange={(event) => setQueryDraft(event.target.value)} placeholder="Search headlines or companies" aria-label="Search headlines or companies" /><button type="submit">Search</button></form>
        <span className="updated-at"><Clock3 size={14} />{feed?.fetched_at ? `Updated ${new Date(feed.fetched_at).toLocaleString()}` : 'Not yet updated'}</span>
      </div>
      {error && <div className="error-banner">{error}</div>}
      {feed?.errors?.length > 0 && <div className="warning-banner">{feed.errors.join(' ')}</div>}
      {statusByProvider.length > 0 && <details className="provider-transparency"><summary>Sources and availability</summary><div>{statusByProvider.map((item) => <span key={item.source} className={`provider-state ${item.status}`}>{item.source}: {item.status} · {item.unique_count ?? 0} matched</span>)}</div></details>}
      {feed?.sentiment_status === 'analyzing' && <p className="sentiment-progress">Articles are ready. FinBERT is analyzing them in the background; labels will appear as each batch completes.</p>}
      {feed?.sentiment_error && <div className="warning-banner">{feed.sentiment_error}</div>}

      <section className="newsroom-filters" aria-label="News filters">
        <div className="category-tabs"><button className={!filters.category ? 'selected' : ''} onClick={() => { setPage(1); setFilters({ ...filters, category: '' }); }}>All financial news</button>{categories.map((category) => <button key={category.name} className={filters.category === category.name ? 'selected' : ''} onClick={() => { setPage(1); setFilters({ ...filters, category: category.name }); }}>{category.name}<span>{category.count}</span></button>)}</div>
        <div className="newsroom-filter-row">
          <label>Publisher<select value={filters.source} onChange={(event) => { setPage(1); setFilters({ ...filters, source: event.target.value }); }}><option value="">All sources</option>{sources.map((source) => <option value={source.name} key={source.name}>{source.name}</option>)}</select></label>
          <label>Sentiment<select value={filters.sentiment} onChange={(event) => { setPage(1); setFilters({ ...filters, sentiment: event.target.value }); }}><option value="">All sentiment</option><option value="positive">Positive</option><option value="neutral">Neutral</option><option value="negative">Negative</option></select></label>
          <label>From<input type="date" value={filters.date_from} onChange={(event) => { setPage(1); setFilters({ ...filters, date_from: event.target.value }); }} /></label>
          <label>To<input type="date" value={filters.date_to} onChange={(event) => { setPage(1); setFilters({ ...filters, date_to: event.target.value }); }} /></label>
          <label>Sort<select value={filters.sort} onChange={(event) => { setPage(1); setFilters({ ...filters, sort: event.target.value }); }}><option value="relevance">Prioritized</option><option value="newest">Newest</option></select></label>
        </div>
      </section>

      {loading && !feed && <LoadingState message="Loading financial coverage…" />}
      {!loading && !error && feed?.total === 0 && <EmptyState title="No articles match these filters" description="Try another category, source, search term, or date range." />}
      {featured && <section className="featured-section"><div className="section-heading newsroom-section-heading"><div><span>FEATURED BY RECENCY AND FINANCIAL RELEVANCE</span><p>Priority is a transparent application score, not verification or factual importance.</p></div><strong>{feed.total} stories</strong></div><ArticleCard article={featured} featured onOpen={openArticle} /></section>}
      {visible.length > 0 && <section className="latest-section"><div className="section-heading newsroom-section-heading"><h2>Latest coverage</h2><span>{feed?.total || 0} articles</span></div><div className="newsroom-list">{visible.map((article) => <ArticleCard article={article} key={article.article_id} onOpen={openArticle} />)}</div></section>}
      {feed?.total > PAGE_SIZE && <nav className="pagination" aria-label="News pages"><button className="secondary-action" disabled={page <= 1} onClick={() => setPage((current) => Math.max(1, current - 1))}><ChevronLeft size={16} />Previous</button><span>Page {page} of {totalPages}</span><button className="secondary-action" disabled={page >= totalPages} onClick={() => setPage((current) => Math.min(totalPages, current + 1))}>Next<ChevronRight size={16} /></button></nav>}
      <p className="model-note">Sentiment is generated by FinBERT and describes article tone. It is not a truthfulness or price-movement score.</p>
    </>}
  </div>;
}

export default FinancialNewsroom;
