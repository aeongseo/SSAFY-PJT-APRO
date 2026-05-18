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

  // 카카오맵 / 네비 앱 스타일 셸: 뷰포트 전체 위에 Sidebar / Header / Main 을
  // 각각 플로팅 카드로 띄운다. 다음 커밋에서 맵 배경 레이어가 이 셸 뒤로 들어오면
  // Sidebar/Header/Main 사이의 빈틈으로 맵이 비쳐 보이게 된다.
  //
  // 위치 산수 (단위: px):
  //   GAP=16, SIDEBAR_W=240, HEADER_H=56
  //   Sidebar:  top 16, left 16, bottom 16, width 240
  //   Header:   top 16, left 272 (=16+240+16), right 16, height 56
  //   Main:     top 88 (=16+56+16), left 272, right 16, bottom 16
  return (
    <div className="h-screen overflow-hidden bg-zinc-950 text-white relative">
      {/* 좌측 세로 플로팅 사이드바 */}
      <div className="absolute top-4 left-4 bottom-4 w-60">
        <Sidebar />
      </div>

      {/* 상단 가로 플로팅 헤더 — 사이드바 우측부터 시작 */}
      <div className="absolute top-4 left-[17rem] right-4 h-14">
        <Header />
      </div>

      {/* 메인 콘텐츠 — 헤더 아래, 사이드바 우측, 자체 스크롤.
          기존 페이지들이 main 의 p-8 패딩을 가정하므로 그대로 유지한다.
          (3-B 에서 페이지가 플로팅 카드 형태로 바뀌면 이 패딩은 카드 자체로 흡수) */}
      <main className="absolute top-[5.5rem] left-[17rem] right-4 bottom-4 overflow-auto p-4">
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
  );
}
