import { useEffect, useState } from 'react';
import { modelsAPI } from '../services/api';

function ModelLab() {
  const [baseline, setBaseline] = useState(null);
  const [direction, setDirection] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([modelsAPI.baselineReport(), modelsAPI.directionReport(), modelsAPI.comparisonReport()])
      .then(([base, dir, comp]) => {
        setBaseline(base.data);
        setDirection(dir.data);
        setComparison(comp.data);
      })
      .catch((err) => setError(err.response?.data?.detail || 'Evaluation reports could not be loaded.'));
  }, []);

  const runComparison = async () => {
    try {
      const response = await modelsAPI.compare();
      setComparison(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Comparison could not be loaded.');
    }
  };

  return (
    <div>
      <div className="toolbar"><div><h2>Model lab & evaluation</h2><p>Verified artifacts and held-out metrics.</p></div></div>
      {error && <div className="error-banner">{error}</div>}

      {baseline && (
        <section className="model-section">
          <div className="section-heading"><span>SENTIMENT</span><h2>{baseline.model_name}</h2></div>
          <div className="metric-grid">
            <div className="metric-card"><span>Accuracy</span><strong>{(baseline.accuracy * 100).toFixed(2)}%</strong></div>
            <div className="metric-card"><span>Macro F1</span><strong>{(baseline.f1_macro * 100).toFixed(2)}%</strong></div>
            <div className="metric-card"><span>Test rows</span><strong>{baseline.test_rows}</strong></div>
            <div className="metric-card"><span>Training rows</span><strong>{baseline.train_rows}</strong></div>
          </div>
          <div className="table-wrap">
            <table><thead><tr><th>Class</th><th>Precision</th><th>Recall</th><th>F1</th><th>Support</th></tr></thead>
              <tbody>{Object.entries(baseline.per_class).map(([label, metrics]) => <tr key={label}><td>{label}</td><td>{metrics.precision.toFixed(3)}</td><td>{metrics.recall.toFixed(3)}</td><td>{metrics.f1.toFixed(3)}</td><td>{metrics.support}</td></tr>)}</tbody>
            </table>
          </div>
          <details className="details-panel">
            <summary>Misclassified examples ({baseline.incorrect_predictions?.length || 0})</summary>
            <div className="table-wrap"><table><thead><tr><th>Sentence</th><th>Actual</th><th>Predicted</th></tr></thead>
              <tbody>{baseline.incorrect_predictions?.slice(0,20).map((item,index)=><tr key={index}><td>{item.sentence}</td><td>{item.actual}</td><td>{item.predicted}</td></tr>)}</tbody>
            </table></div>
          </details>
        </section>
      )}

      {comparison && (
        <section className="model-section">
          <div className="toolbar"><div><h2>Shared-split comparison</h2><p>Exploratory only</p></div><button className="secondary-action" onClick={runComparison}>Run shared-split comparison</button></div>
          <div className="info-banner">
            <strong>Exploratory only</strong>
            <span>{comparison.comparison_warning}</span>
          </div>
        </section>
      )}

      {direction && (
        <section className="model-section">
          <div className="section-heading"><span>MARKET DIRECTION</span><h2>Stock direction model</h2></div>
          <div className="metric-grid">
            <div className="metric-card"><span>Test accuracy</span><strong>{(direction.test.accuracy * 100).toFixed(2)}%</strong></div>
            <div className="metric-card"><span>Majority baseline</span><strong>{(direction.majority_baseline_test.accuracy * 100).toFixed(2)}%</strong></div>
            <div className="metric-card"><span>Macro F1</span><strong>{direction.test.f1_macro.toFixed(3)}</strong></div>
            <div className="metric-card"><span>Status</span><strong>{direction.model_status || 'experimental'}</strong></div>
          </div>
          <div className="warning-banner">This price-only model does not beat the majority baseline and must not be described as reliable. It does not produce eligible stock estimates.</div>
          <p className="model-note">{direction.limitations}</p>
        </section>
      )}
    </div>
  );
}

export default ModelLab;
