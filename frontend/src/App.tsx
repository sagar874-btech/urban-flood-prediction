import { Route, Routes } from 'react-router-dom'
import Shell from './layouts/Shell'
import Overview from './pages/Overview'
import LiveMap from './pages/LiveMap'
import Predictions from './pages/Predictions'
import History from './pages/History'
import Alerts from './pages/Alerts'
import Incidents from './pages/Incidents'
import ModelInsights from './pages/ModelInsights'
import About from './pages/About'
import HistoricalResearch from './pages/HistoricalResearch'
import Login from './pages/Login'

export default function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Overview />} />
        <Route path="map" element={<LiveMap />} />
        <Route path="predictions" element={<Predictions />} />
        <Route path="history" element={<History />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="incidents" element={<Incidents />} />
        <Route path="model" element={<ModelInsights />} />
        <Route path="research" element={<HistoricalResearch />} />
        <Route path="about" element={<About />} />
        <Route path="login" element={<Login />} />
        <Route path="*" element={<div className="py-24 text-center"><p className="label">404</p><h1 className="h-display mt-3 text-6xl">Not found</h1></div>} />
      </Route>
    </Routes>
  )
}
