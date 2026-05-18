import { AlertTriangle, BarChart3, Bot, ClipboardList, Map, type LucideIcon } from 'lucide-react';
import { NavLink } from 'react-router-dom';

import { cn } from '@/lib/utils';

interface MenuItem {
  to: string;
  label: string;
  icon: LucideIcon;
}

const MENU_ITEMS: MenuItem[] = [
  { to: '/admin/overview', label: '개요', icon: BarChart3 },
  { to: '/admin/slots', label: '슬롯 맵', icon: Map },
  { to: '/admin/records', label: '주차 기록', icon: ClipboardList },
  { to: '/admin/robots', label: '로봇', icon: Bot },
  { to: '/admin/emergency', label: '긴급 로그', icon: AlertTriangle },
];

export default function Sidebar() {
  return (
    <aside className="w-60 shrink-0 bg-zinc-900 border-r border-zinc-800 flex flex-col">
      <div className="px-6 h-16 flex items-center border-b border-zinc-800">
        <h1 className="text-xl font-bold text-white">apro 관제</h1>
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
                    : 'text-zinc-400 hover:text-white hover:bg-zinc-800',
                )
              }
            >
              <Icon className="w-5 h-5 shrink-0" aria-hidden="true" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="px-6 py-4 border-t border-zinc-800 text-xs text-zinc-500">
        v0.1.0
      </div>
    </aside>
  );
}
