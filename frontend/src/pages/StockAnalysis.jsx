import { useState } from 'react';
import { Search } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { stocksAPI } from '../services/api';
import EmptyState from '../components/common/EmptyState';

function StockAnalysis() {
  const [ticker, setTicker] = useState('');
  const [period, setPeriod] = useState('1y');
  const [data, setData] = useState(null);
  const [direction, setDirection] = useState(null);
  const [directionError, setDirectionError] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    if (!ticker.trim()) return;
    setLoading(true);
    setError('');
    setDirectionError('');
    try {
      const history = await stocksAPI.history(ticker, period);
      setData(history.data);
      setDirection(null);
      try {
        const estimate = await stocksAPI.direction(ticker);
        setDirection(estimate.data);
      } catch (err) {
        setDirectionError(err.response?.data?.detail || 'Direction model status could not be loaded.');
      }
    } catch (err) {
      setData(null);
      setDirection(null);
      setError(err.response?.data?.detail || 'Historical market data could not be loaded.');
    } finally {
      setLoading(false);
    }
  };

  const latest = data?.latest;

  return (
    <div>
      <form className="stock-search" onSubmit={submit}>
        <label>Ticker symbol<input value={ticker} onChange={(event) => setTicker(event.target.value.toUpperCase())} placeholder="AAPL, RELIANCE.NS, TCS.NS" /></label>
        <label>Period<select value={period} onChange={(event) => setPeriod(event.target.value)}>{['1mo','3mo','6mo','1y','2y','5y'].map((value) => <option key={value}>{value}</option>)}</select></label>
        <button className="primary-action" disabled={loading}><Search size={16} /> {loading ? 'Loading...' : 'Load history'}</button>
      </form>
      {error && <div className="error-banner">{error}</div>}
      {!data && !error && <EmptyState title="No ticker selected" description="Enter a Yahoo Finance ticker to review real historical daily prices." />}
      {data && (
        <>
          <div className="metric-grid">
            <div className="metric-card"><span>Latest close</span><strong>{latest?.close?.toLocaleString(undefined, {maximumFractionDigits:2}) ?? '-'}</strong></div>
            <div className="metric-card"><span>Latest adjusted close</span><strong>{latest?.adjusted_close?.toLocaleString(undefined, {maximumFractionDigits:2}) ?? '-'}</strong></div>
            <div className="metric-card"><span>Daily change</span><strong>{latest?.daily_change_pct?.toFixed(2) ?? '-'}%</strong></div>
            <div className="metric-card"><span>Latest session</span><strong>{latest?.date || '-'}</strong></div>
          </div>
          <div className="chart-card">
            <h3>Daily close history</h3>
            <div className="chart-height">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.rows}>
                  <CartesianGrid stroke="#374151" strokeDasharray="3 3" />
                  <XAxis dataKey="date" minTickGap={40} tick={{fill:'#9CA3AF',fontSize:12}} />
                  <YAxis domain={['auto','auto']} tick={{fill:'#9CA3AF',fontSize:12}} />
                  <Tooltip contentStyle={{background:'#1F2937',border:'1px solid #374151',borderRadius:'8px'}} />
                  <Line type="monotone" dataKey="close" stroke="#3B82F6" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
          {direction && (
            <div className="info-banner">
              <strong>Direction model status: {direction.status}</strong>
              <span>{direction.eligible ? `${direction.estimate} estimate (${(direction.probability * 100).toFixed(1)}% raw probability)` : 'No direction estimate is eligible; the verified model did not beat the majority baseline.'}</span>
            </div>
          )}
          {directionError && <div className="error-banner">{directionError}</div>}
        </>
      )}
    </div>
  );
}

export default StockAnalysis;
