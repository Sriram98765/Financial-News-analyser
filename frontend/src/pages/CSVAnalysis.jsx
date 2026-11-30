import { useState } from 'react';
import { Upload } from 'lucide-react';
import { csvAPI } from '../services/api';

function CSVAnalysis() {
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const upload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setLoading(true);
    setError('');
    try {
      const response = await csvAPI.upload(file);
      setResult(response.data);
    } catch (err) {
      setResult(null);
      setError(err.response?.data?.detail || 'CSV analysis failed.');
    } finally {
      setLoading(false);
    }
  };

  const counts = result ? result.articles.reduce((acc, article) => {
    acc[article.sentiment] = (acc[article.sentiment] || 0) + 1;
    return acc;
  }, {}) : {};

  return (
    <div>
      <div className="toolbar">
        <div><h2>CSV article analysis</h2><p>Upload a UTF-8 CSV with a title column.</p></div>
      </div>
      <label className="upload-panel">
        <Upload size={22} />
        <span>{loading ? 'Analyzing...' : 'Choose CSV file'}</span>
        <input type="file" accept=".csv,text/csv" onChange={upload} disabled={loading} />
      </label>
      {error && <div className="error-banner">{error}</div>}
      {result && (
        <>
          <div className="metric-grid">
            <div className="metric-card"><span>Articles imported</span><strong>{result.count}</strong></div>
            <div className="metric-card"><span>Positive articles</span><strong>{counts.positive || 0}</strong></div>
            <div className="metric-card"><span>Neutral articles</span><strong>{counts.neutral || 0}</strong></div>
            <div className="metric-card"><span>Negative articles</span><strong>{counts.negative || 0}</strong></div>
          </div>
          <div className="table-wrap">
            <table><thead><tr><th>Title</th><th>Company</th><th>Sentiment</th><th>Score</th></tr></thead>
              <tbody>{result.articles.map((article, index) => <tr key={`${article.title}-${index}`}><td>{article.title}</td><td>{article.company || '-'}</td><td><span className={`sentiment-badge ${article.sentiment}`}>{article.sentiment}</span></td><td>{(article.sentiment_score * 100).toFixed(1)}%</td></tr>)}</tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

export default CSVAnalysis;
