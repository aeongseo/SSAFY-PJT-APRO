import { useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';

import { fetchRecordsWithDetails, recordsDetailedQueryKey } from '@/api/record';
import { useAuth } from '@/hooks/useAuth';
import { useEmergencyNotifications } from '@/hooks/useEmergencyNotifications';
import { useParkingStatusStream } from '@/hooks/useParkingStatusStream';
import { WS_AUTH_FAILURE_EVENT } from '@/hooks/useWebSocket';
import { cn } from '@/lib/utils';
import { presetToRange } from './ReportsPage';

import EmergencyPage from './EmergencyPage';
import LoginPage from './LoginPage';
import { MapProvider } from './MapContext';
import OverviewPage from './OverviewPage';
import RecordsPage from './RecordsPage';
import ReportsPage from './ReportsPage';
import RobotDetailPage from './RobotDetailPage';
import RobotsPage from './RobotsPage';
import SlotsPage from './SlotsPage';
import AdminMapBackground from './components/AdminMapBackground';
import Header from './components/Header';
import Sidebar from './components/Sidebar';

// 페이지 콘텐츠가 플로팅 카드만 띄우고 빈 영역 클릭이 맵 배경까지 전달돼야 하는
// 라우트 목록. 여기 들어 있으면 main 컨테이너가 pointer-events-none 으로 바뀐다.
// 후속 커밋에서 Robots / RobotDetail 등이 추가될 예정.
const MAP_INTERACTIVE_ROUTES = new Set<string>(['/admin/slots']);

// 맵 배경을 숨길 라우트 프리픽스 — Overview / Records / Emergency / Robots(목록·상세) 는
// 데이터·리스트 중심 페이지라 맵 배경이 시각적 부가가치를 주지 않는다.
// '/admin/robots' 는 자체뿐 아니라 /admin/robots/:id 까지 매칭한다 (startsWith).
// (Robot Detail 페이지에는 후속 커밋에서 별도 "내 위치" 미니맵 카드를 추가 예정.)
const HIDE_MAP_PREFIXES = [
  '/admin/overview',
  '/admin/records',
  '/admin/reports',
  '/admin/emergency',
  '/admin/robots',
];

function shouldHideMap(pathname: string): boolean {
  return HIDE_MAP_PREFIXES.some(
    (p) => pathname === p || pathname.startsWith(`${p}/`),
  );
}

/**
 * 인증 가드 + 어드민 셸 (INFRA-281).
 *
 * - /admin/login : 비인증 상태에서 누구나 접근. 인증된 상태로 들어오면 overview 로 리다이렉트.
 * - /admin/*    : 인증 필수. 비인증이면 /admin/login 으로 리다이렉트하고 state.from 으로 원경로 보존.
 */
export default function AdminLayout() {
  const { isAuthenticated } = useAuth();
  const location = useLocation();

  // 어드민 라우트는 다크 모드 — html 에 'dark' 클래스 토글.
  // Tailwind darkMode: 'class' 설정 기반. 키오스크로 빠질 때 정상적으로 제거된다.
  useEffect(() => {
    document.documentElement.classList.add('dark');
    return () => document.documentElement.classList.remove('dark');
  }, []);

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
  // 새 긴급 로그 발생 시 어느 페이지에 있든 toast 알림.
  useEmergencyNotifications();
  const location = useLocation();
  const navigate = useNavigate();
  const { logout } = useAuth();
  const queryClient = useQueryClient();

  // ─── 무거운 record-detail 집계 사전 워밍 ───────────────────────────
  // HourlyEntriesChart(오늘) / ReportsPage(7d 기본) 가 list 100건 + detail 100건을
  // 호출하는데, detail 을 병렬로 쏘면 배포 BE 가 503 폭주를 일으킨다.
  // → fetchRecordsWithDetails 가 직렬+throttle(150ms) 로 안전하게 가져온다.
  // → 어드민 셸 mount 시점에 백그라운드로 prefetch 해 두면, 사용자가 Overview/Reports
  //   에 진입할 즈음엔 5분 staleTime 캐시에 이미 데이터가 있다.
  // 두 키 모두 ReportsPage 의 presetToRange + recordsDetailedQueryKey 와 동일.
  useEffect(() => {
    // 오늘
    const today = presetToRange('today');
    if (today) {
      const params = { date_from: today.from, date_to: today.to, size: 100 };
      queryClient.prefetchQuery({
        queryKey: recordsDetailedQueryKey(params),
        queryFn: () => fetchRecordsWithDetails(params),
      });
    }
    // 7d (Reports 기본 preset)
    const sevenDays = presetToRange('7d');
    if (sevenDays) {
      const params = { date_from: sevenDays.from, date_to: sevenDays.to, size: 100 };
      queryClient.prefetchQuery({
        queryKey: recordsDetailedQueryKey(params),
        queryFn: () => fetchRecordsWithDetails(params),
      });
    }
  }, [queryClient]);

  // WS 가 BE 로부터 인증 거절(4401/4403) 을 받으면 토큰이 stale 한 상태.
  // 어떤 위치에서 발생하든 한 번만 로그아웃 + 로그인 화면으로 보낸다.
  useEffect(() => {
    const handler = () => {
      logout();
      navigate('/admin/login', { replace: true, state: { from: location.pathname } });
    };
    window.addEventListener(WS_AUTH_FAILURE_EVENT, handler);
    return () => window.removeEventListener(WS_AUTH_FAILURE_EVENT, handler);
  }, [logout, navigate, location.pathname]);

  // 슬롯 등 "맵 인터랙티브" 라우트에서는 main 이 클릭을 가로채지 않게 해 빈 공간 클릭이
  // 배경 맵의 슬롯/로봇/배경에 도달하도록 한다. 단 이 경우 main 의 wheel 스크롤도 막히므로
  // 해당 페이지는 자체 스크롤 컨테이너를 두거나 콘텐츠가 뷰포트를 넘지 않게 설계해야 한다.
  const mainPassThrough = MAP_INTERACTIVE_ROUTES.has(location.pathname);
  const showMap = !shouldHideMap(location.pathname);

  // 카카오맵 / 네비 앱 스타일 셸: 뷰포트 전체 위에 Sidebar / Header / Main 을
  // 각각 플로팅 카드로 띄우고, 뒤에 AdminMapBackground 가 풀스크린으로 깔린다.
  //
  // 위치 산수 (단위: px):
  //   GAP=16, SIDEBAR_W=240, HEADER_H=56
  //   Sidebar:  top 16, left 16, bottom 16, width 240
  //   Header:   top 16, left 272 (=16+240+16), right 16, height 56
  //   Main:     top 88 (=16+56+16), left 272, right 16, bottom 16
  return (
    <MapProvider>
      <div className="h-screen overflow-hidden bg-slate-900 text-white relative">
        {/* 맵 배경 — main 영역에 깔린다. Overview 등은 숨김. */}
        {showMap && <AdminMapBackground />}

        {/* 좌측 세로 플로팅 사이드바 — main 콘텐츠 위 (드롭다운/팝오버가 가려지지 않게) */}
        <div className="absolute top-4 left-4 bottom-4 w-60 z-20">
          <Sidebar />
        </div>

        {/* 상단 가로 플로팅 헤더 — 사이드바 우측부터 시작. 헤더 내부 팝오버(헬스 디테일 등)가
            main 의 텍스트 위에 자연스럽게 떠야 하므로 main(default stacking) 보다 위 z-index. */}
        <div className="absolute top-4 left-[17rem] right-4 h-14 z-20">
          <Header />
        </div>

        {/* 메인 콘텐츠 — 헤더 아래, 사이드바 우측. 라우트에 따라 클릭 통과 여부가 갈린다. */}
        <main
          className={cn(
            'absolute top-[5.5rem] left-[17rem] right-4 bottom-4 overflow-auto p-4',
            mainPassThrough && 'pointer-events-none',
          )}
        >
          <Routes>
            <Route index element={<Navigate to="overview" replace />} />
            <Route path="overview" element={<OverviewPage />} />
            <Route path="slots" element={<SlotsPage />} />
            <Route path="records" element={<RecordsPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="robots" element={<RobotsPage />} />
            <Route path="robots/:robotId" element={<RobotDetailPage />} />
            <Route path="emergency" element={<EmergencyPage />} />
          </Routes>
        </main>
      </div>
    </MapProvider>
  );
}
