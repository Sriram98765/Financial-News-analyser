import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Clock } from 'lucide-react';

const pageTitles = {
  '/app': 'Overview',
  '/newsroom': 'Financial Newsroom',
  '/company-insights': 'Company Insights',
  '/settings': 'Settings', '/history': 'History', '/assistant': 'Financial Assistant', '/nlp-lab': 'NLP Evaluation Lab',
};

function Header() {
  const location = useLocation();
  const [time, setTime] = useState(new Date());

  useEffect(() => {
    const timer = setInterval(() => setTime(new Date()), 30000);
    return () => clearInterval(timer);
  }, []);

  const title = location.pathname.startsWith('/newsroom') ? 'Financial Newsroom' : (pageTitles[location.pathname] || 'FinPulse');

  return (
    <header className="app-header">
      <h1>{title}</h1>

      <div className="flex items-center gap-4">
        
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
