import { Navigate, Route, Routes } from 'react-router-dom';

import EmergencyPage from './EmergencyPage';
import OverviewPage from './OverviewPage';
import RecordsPage from './RecordsPage';
import RobotsPage from './RobotsPage';
import SlotsPage from './SlotsPage';
import Header from './components/Header';
import Sidebar from './components/Sidebar';

export default function AdminLayout() {
  return (
    <div className="min-h-screen bg-zinc-950 text-white flex">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0">
        <Header />
        <main className="flex-1 overflow-auto p-8">
          <Routes>
            <Route index element={<Navigate to="overview" replace />} />
            <Route path="overview" element={<OverviewPage />} />
            <Route path="slots" element={<SlotsPage />} />
            <Route path="records" element={<RecordsPage />} />
            <Route path="robots" element={<RobotsPage />} />
            <Route path="emergency" element={<EmergencyPage />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
