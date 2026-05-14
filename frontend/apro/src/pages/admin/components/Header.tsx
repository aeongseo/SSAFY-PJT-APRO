import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';

import { useAuth } from '@/hooks/useAuth';

/** 어드민 상단 헤더 — 현재 시각, 시스템 상태, 로그아웃 버튼. */
export default function Header() {
  const [now, setNow] = useState(new Date());
  const { logout } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const handleLogout = () => {
    logout();
    navigate('/admin/login', { replace: true });
  };

  return (
    <header className="h-16 bg-zinc-900 border-b border-zinc-800 px-6 flex items-center justify-between">
      <div className="flex items-center gap-3">
        <span className="inline-block w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
        <span className="text-sm text-zinc-300">시스템 정상</span>
      </div>

      <div className="flex items-center gap-4">
        <div className="text-sm text-zinc-400 tabular-nums">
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
          className="text-xs text-zinc-400 hover:text-white border border-zinc-700 hover:border-zinc-500 rounded px-2 py-1"
        >
          로그아웃
        </button>
      </div>
    </header>
  );
}
