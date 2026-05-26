import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';

import { useAuth } from '@/hooks/useAuth';

import { useMapContext } from '../MapContext';
import EstopAllButton from './EstopAllButton';
import HealthIndicator from './HealthIndicator';

/** 어드민 상단 헤더 — 키오스크 복귀 / 현재 시각 / 시스템 상태 / 로그아웃. */
export default function Header() {
  const [now, setNow] = useState(new Date());
  const { logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  // Slots 라우트에서만 슬롯 통계를 헤더 우측에 표시한다 (맵 위에 별도 카드 띄우지 않도록).
  const { slotsQuery } = useMapContext();
  const isSlotsRoute = location.pathname === '/admin/slots';
  const slotStats = isSlotsRoute ? slotsQuery.data : null;

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const handleLogout = () => {
    logout();
    navigate('/admin/login', { replace: true });
  };

  return (
    // 플로팅 바 — 외부 위치/사이즈는 AdminLayout 의 absolute positioning 으로 결정.
    // h-full / w-full 로 부모를 채우고, 카드 자체 스타일(둥근 모서리·테두리·그림자)만 책임진다.
    <header className="h-full w-full bg-slate-800/90 backdrop-blur-md border border-slate-700 rounded-2xl shadow-2xl px-6 flex items-center justify-between">
      <div className="flex items-center gap-4">
        {/* 키오스크 단말에서 어드민 모드로 들어온 경우 빠르게 복귀할 수 있도록 (INFRA-294). */}
        <Link
          to="/"
          className="text-xs text-slate-500 hover:text-slate-200 border border-slate-600 hover:border-slate-500 rounded px-2 py-1 transition-colors"
        >
          ← 키오스크
        </Link>
        {/* 실시간 인프라 상태 (DB/Redis/MQTT/Graph) — 5s 폴링, hover 시 디테일 */}
        <HealthIndicator />
      </div>

      <div className="flex items-center gap-4">
        {slotStats && (
          <div className="text-sm text-slate-300 border-r border-slate-600 pr-4">
            전체{' '}
            <span className="font-bold text-white tabular-nums">{slotStats.total_slots}</span>
            <span className="text-slate-600 mx-2">·</span>
            사용 가능{' '}
            <span className="font-bold text-emerald-400 tabular-nums">
              {slotStats.total_available}
            </span>
          </div>
        )}
        {/* 전체 비상 정지 / 재개 */}
        <EstopAllButton />
        <div className="text-sm text-slate-400 tabular-nums">
          {now.toLocaleString('ko-KR', {
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: false,
          })}
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="text-xs text-slate-400 hover:text-white border border-slate-600 hover:border-slate-500 rounded px-2 py-1"
        >
          로그아웃
        </button>
      </div>
    </header>
  );
}
