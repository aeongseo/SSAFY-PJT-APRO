import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

interface Props {
  label: string;
  value: ReactNode;
  /** 부가 설명 (오른쪽 작은 글씨, 예: "/ 28") */
  suffix?: ReactNode;
  /** 진행률 0~1. 있을 때만 하단 막대 표시. */
  progress?: number;
  /** 우상단 아이콘 또는 라벨 */
  badge?: ReactNode;
  /** placeholder/error 상태 */
  state?: 'normal' | 'loading' | 'error';
  className?: string;
}

export default function StatCard({
  label,
  value,
  suffix,
  progress,
  badge,
  state = 'normal',
  className,
}: Props) {
  return (
    <div
      className={cn(
        'bg-slate-800 border border-slate-700 rounded-xl p-5 flex flex-col gap-3',
        className,
      )}
    >
      <div className="flex items-start justify-between">
        <span className="text-sm text-slate-400">{label}</span>
        {badge && <span className="text-xs text-slate-500">{badge}</span>}
      </div>

      <div className="flex items-baseline gap-2">
        {state === 'loading' ? (
          <span className="text-3xl font-bold text-slate-600 tabular-nums">—</span>
        ) : state === 'error' ? (
          <span className="text-sm text-slate-500">BE 준비 중</span>
        ) : (
          <>
            <span className="text-3xl font-bold text-white tabular-nums">{value}</span>
            {suffix && <span className="text-sm text-slate-500">{suffix}</span>}
          </>
        )}
      </div>

      {progress != null && state === 'normal' && (
        <div className="h-1.5 bg-slate-700 rounded-full overflow-hidden">
          <div
            className="h-full bg-sky-500 transition-all"
            style={{ width: `${Math.min(100, Math.max(0, progress * 100))}%` }}
          />
        </div>
      )}
    </div>
  );
}
