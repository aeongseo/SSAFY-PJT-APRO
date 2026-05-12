import { Navigate, Route, Routes } from 'react-router-dom';

import { useParkingStatusStream } from '@/hooks/useParkingStatusStream';

import EmergencyPage from './EmergencyPage';
import OverviewPage from './OverviewPage';
import RecordsPage from './RecordsPage';
import RobotDetailPage from './RobotDetailPage';
import RobotsPage from './RobotsPage';
import SlotsPage from './SlotsPage';
import Header from './components/Header';
import Sidebar from './components/Sidebar';

export default function AdminLayout() {
  // 어드민 진입 시 /ws/parking/status 를 전역 구독해 슬롯·기록 캐시를 자동 무효화한다.
  // 모든 하위 페이지(개요/슬롯/기록/...)가 같은 이벤트로 갱신되도록 레이아웃 레벨에 둔다.
  useParkingStatusStream();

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
            <Route path="robots/:robotId" element={<RobotDetailPage />} />
            <Route path="emergency" element={<EmergencyPage />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
