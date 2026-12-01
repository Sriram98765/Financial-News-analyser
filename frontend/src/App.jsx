import { Routes, Route } from 'react-router-dom';
import MainLayout from './components/layout/MainLayout';
import Home from './pages/Home';
import LiveAnalysis from './pages/LiveAnalysis';
import CSVAnalysis from './pages/CSVAnalysis';
import StockAnalysis from './pages/StockAnalysis';
import ModelLab from './pages/ModelLab';
import Settings from './pages/Settings';
import { NewsDataProvider } from './context/NewsDataContext';

function App() {
  return (
    <NewsDataProvider><Routes>
      <Route element={<MainLayout />}>
        <Route path="/" element={<Home />} />
        <Route path="/live-analysis" element={<LiveAnalysis />} />
        <Route path="/csv-analysis" element={<CSVAnalysis />} />
        <Route path="/stock-analysis" element={<StockAnalysis />} />
        <Route path="/model-lab" element={<ModelLab />} />
        <Route path="/settings" element={<Settings />} />
      </Route>
    </Routes></NewsDataProvider>
  );
}

export default App;
