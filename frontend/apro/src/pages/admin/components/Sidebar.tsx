import { AlertTriangle, BarChart3, Bot, ClipboardList, LineChart, Map, type LucideIcon } from 'lucide-react';
import { NavLink } from 'react-router-dom';

import { useEmergencyLogs } from '@/api/emergency';
import { cn } from '@/lib/utils';

interface MenuItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** "긴급 로그" 처럼 우측에 카운트 뱃지를 표시하려면 키. */
  badge?: 'emergency';
}

const MENU_ITEMS: MenuItem[] = [
  { to: '/admin/overview', label: '개요', icon: BarChart3 },
  { to: '/admin/slots', label: '슬롯 맵', icon: Map },
  { to: '/admin/records', label: '주차 기록', icon: ClipboardList },
  { to: '/admin/robots', label: '로봇', icon: Bot },
  { to: '/admin/reports', label: '리포트', icon: LineChart },
  { to: '/admin/emergency', label: '긴급 로그', icon: AlertTriangle, badge: 'emergency' },
];

export default function Sidebar() {
  // 미해결 긴급 로그 개수 — '긴급 로그' 메뉴 우측 빨간 뱃지에 표시.
  const { data: emergencyData } = useEmergencyLogs({ resolved: false });
  const unresolvedCount = emergencyData?.items.length ?? 0;
  return (
    // 플로팅 카드 — 외부 위치/사이즈는 AdminLayout 의 absolute positioning 으로 결정.
    // h-full / w-full 로 부모 컨테이너를 가득 채우며, 카드 자체 스타일(둥근 모서리·테두리·그림자)만 책임진다.
    <aside className="h-full w-full bg-slate-800/90 backdrop-blur-md border border-slate-700 rounded-2xl shadow-2xl flex flex-col overflow-hidden">
      <div className="px-6 h-14 flex items-center border-b border-slate-700/80">
        <h1 className="text-lg font-bold text-white">apro 관제</h1>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1">
        {MENU_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-sky-500/10 text-sky-400'
                    : 'text-slate-400 hover:text-white hover:bg-slate-700',
                )
              }
            >
              <Icon className="w-5 h-5 shrink-0" aria-hidden="true" />
              <span className="flex-1">{item.label}</span>
              {item.badge === 'emergency' && unresolvedCount > 0 && (
                <span className="inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full bg-rose-500 text-white text-xs font-bold tabular-nums">
                  {unresolvedCount > 99 ? '99+' : unresolvedCount}
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      <div className="px-6 py-3 border-t border-slate-700/80 text-xs text-slate-500">
        v0.1.0
      </div>
    </aside>
  );
}
