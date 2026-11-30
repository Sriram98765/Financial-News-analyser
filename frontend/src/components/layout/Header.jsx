import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Clock } from 'lucide-react';
import StatusBadge from '../common/StatusBadge';
import { modelsAPI } from '../../services/api';

const pageTitles = {
  '/': 'Dashboard',
  '/live-analysis': 'Live Analysis',
  '/csv-analysis': 'CSV Analysis',
  '/stock-analysis': 'Stock Analysis',
  '/model-lab': 'Model Lab',
  '/settings': 'Settings',
};

function Header() {
  const location = useLocation();
  const [time, setTime] = useState(new Date());
  const [modelStatus, setModelStatus] = useState(null);

  useEffect(() => {
    const timer = setInterval(() => setTime(new Date()), 30000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    modelsAPI
      .status()
      .then((res) => setModelStatus(res.data))
      .catch(() => {});
  }, [location.pathname]);

  const title = pageTitles[location.pathname] || 'FinPulse';
  const finbertLoaded = modelStatus?.finbert === true;

  return (
    <header className="app-header">
      <h1>{title}</h1>

      <div className="flex items-center gap-4">
        <StatusBadge
          label={finbertLoaded ? 'FinBERT Loaded' : 'FinBERT Not Loaded'}
          variant={finbertLoaded ? 'success' : 'warning'}
        />
        <div className="flex items-center gap-1.5 text-sm text-slate-500">
          <Clock size={14} />
          <span>
            {time.toLocaleTimeString('en-US', {
              hour: '2-digit',
              minute: '2-digit',
            })}
          </span>
        </div>
      </div>
    </header>
  );
}

export default Header;
