import { useEffect } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import Layout from './components/Layout';
import AboutPage from './pages/About';
import AnomaliesPage from './pages/Anomalies';
import DataPage from './pages/Data';
import ForecastPage from './pages/Forecast';
import OverviewPage from './pages/Overview';
import QualityPage from './pages/Quality';
import { AppProvider } from './state';

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior }); }, [pathname]);
  return null;
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <ScrollToTop />
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/forecast" element={<ForecastPage />} />
            <Route path="/quality" element={<QualityPage />} />
            <Route path="/anomalies" element={<AnomaliesPage />} />
            <Route path="/data" element={<DataPage />} />
            <Route path="/about" element={<AboutPage />} />
            <Route path="*" element={<OverviewPage />} />
          </Route>
        </Routes>
      </AppProvider>
    </BrowserRouter>
  );
}
