import { Navigate, Route, Routes, useLocation } from 'react-router-dom';

import { useAuth } from '@/hooks/useAuth';
import { useParkingStatusStream } from '@/hooks/useParkingStatusStream';

import EmergencyPage from './EmergencyPage';
import LoginPage from './LoginPage';
import OverviewPage from './OverviewPage';
import RecordsPage from './RecordsPage';
import RobotDetailPage from './RobotDetailPage';
import RobotsPage from './RobotsPage';
import SlotsPage from './SlotsPage';
import Header from './components/Header';
import Sidebar from './components/Sidebar';

/**
 * 인증 가드 + 어드민 셸 (INFRA-281).
 *
 * - /admin/login : 비인증 상태에서 누구나 접근. 인증된 상태로 들어오면 overview 로 리다이렉트.
 * - /admin/*    : 인증 필수. 비인증이면 /admin/login 으로 리다이렉트하고 state.from 으로 원경로 보존.
 */
export default function AdminLayout() {
  const { isAuthenticated } = useAuth();
  const location = useLocation();

  return (
    <Routes>
      <Route
        path="login"
        element={
          isAuthenticated ? <Navigate to="/admin/overview" replace /> : <LoginPage />
        }
      />
      <Route
        path="*"
        element={
          isAuthenticated ? (
            <AuthenticatedShell />
          ) : (
            <Navigate to="/admin/login" replace state={{ from: location.pathname }} />
          )
        }
      />
    </Routes>
  );
}

/**
 * 인증된 상태에서 사이드바·헤더와 내부 라우팅을 그리는 셸.
 * useParkingStatusStream 등 인증 이후에만 의미 있는 hook 은 이 안에서 활성화한다.
 */
function AuthenticatedShell() {
  // 어드민 진입 시 /ws/parking/status 를 전역 구독해 슬롯·기록 캐시를 자동 무효화한다.
  // 모든 하위 페이지(개요/슬롯/기록/...)가 같은 이벤트로 갱신되도록 레이아웃 레벨에 둔다.
  useParkingStatusStream();

  return (
    // h-screen + overflow-hidden: 외곽을 뷰포트 높이에 고정.
    // 페이지 콘텐츠가 길면 main(overflow-auto) 내부에서만 스크롤되어
    // 슬롯 맵처럼 h-full 로 뷰포트 맞춤을 원하는 페이지가 정확히 동작한다.
    <div className="h-screen overflow-hidden bg-zinc-950 text-white flex">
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
