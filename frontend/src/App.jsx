import { Navigate, Routes, Route, useLocation } from 'react-router-dom';
import MainLayout from './components/layout/MainLayout';
import Home from './pages/Home';
import FinancialNewsroom from './pages/FinancialNewsroom';
import Settings from './pages/Settings';
import CompanyInsights from './pages/CompanyInsights';
import Landing from './pages/Landing';
import Auth from './pages/Auth';
import History from './pages/History';
import FinancialAssistant from './pages/FinancialAssistant';
import NlpLab from './pages/NlpLab';
import { AuthProvider, useAuth } from './context/AuthContext';

function Protected({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="loading-screen">Loading FinPulse…</div>;
  return user ? children : <Navigate to="/login" state={{ from: location.pathname }} replace />;
}

function App() {
  return <AuthProvider><Routes>
    <Route path="/" element={<Landing />} /><Route path="/login" element={<Auth />} /><Route path="/register" element={<Auth mode="register" />} />
    <Route element={<Protected><MainLayout /></Protected>}><Route path="/app" element={<Home />} /><Route path="/newsroom" element={<FinancialNewsroom />} /><Route path="/newsroom/article/:articleId" element={<FinancialNewsroom />} /><Route path="/company-insights" element={<CompanyInsights />} /><Route path="/history" element={<History />} /><Route path="/assistant" element={<FinancialAssistant />} /><Route path="/nlp-lab" element={<NlpLab />} /><Route path="/settings" element={<Settings />} /><Route path="/live-analysis" element={<Navigate to="/newsroom" replace />} /><Route path="/stock-analysis" element={<Navigate to="/company-insights" replace />} /></Route>
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></AuthProvider>;
}

export default App;
