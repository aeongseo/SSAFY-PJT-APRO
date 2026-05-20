// 시스템 헬스 인디케이터 — 어드민 헤더 우측에 표시.
//
// 4개 인프라(DB / Redis / MQTT / Graph) 상태를 작은 dot 으로 컴팩트하게 노출.
//   - 마우스 hover → 일시 노출
//   - 클릭 → 토글(pin/unpin), pinned 상태에선 마우스 떼도 유지
//   - 외부 클릭(document mousedown) 으로 pinned 해제
//
// 폴링은 useHealth (5s).
import { useEffect, useRef, useState } from 'react';

import { useHealth } from '@/api/health';

interface Service {
  key: 'db' | 'redis' | 'mqtt' | 'graph';
  label: string;
}

const SERVICES: Service[] = [
  { key: 'db', label: 'DB' },
  { key: 'redis', label: 'Redis' },
  { key: 'mqtt', label: 'MQTT' },
  { key: 'graph', label: 'Graph' },
];

export default function HealthIndicator() {
  const { data, isError } = useHealth();

  // hover / pinned 둘 중 하나라도 true 면 detail 표시.
  const [hovered, setHovered] = useState(false);
  const [pinned, setPinned] = useState(false);
  const open = hovered || pinned;
  const rootRef = useRef<HTMLDivElement>(null);

  // pinned 상태일 때 외부 클릭(인디케이터 밖) 으로 해제.
  useEffect(() => {
    if (!pinned) return;
    const handler = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setPinned(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [pinned]);

  // 응답 없으면 unknown — 회색 dot.
  if (!data || isError) {
    return (
      <div className="inline-flex items-center gap-2">
        <span className="w-2 h-2 rounded-full bg-slate-500" />
        <span className="text-sm text-slate-500">시스템 상태 불명</span>
      </div>
    );
  }

  // 각 서비스 boolean → on/off.
  const serviceStates: Record<Service['key'], boolean> = {
    db: data.db_connected,
    redis: data.redis_connected,
    mqtt: data.mqtt_connected,
    graph: data.graph_loaded,
  };
  const allHealthy = SERVICES.every((s) => serviceStates[s.key]);
  const overallLabel =
    data.status === 'healthy' && allHealthy
      ? '시스템 정상'
      : data.status === 'degraded' || !allHealthy
        ? '일부 장애'
        : '시스템 장애';
  const overallColor =
    data.status === 'healthy' && allHealthy
      ? 'bg-emerald-400'
      : 'bg-amber-400';

  return (
    <div
      ref={rootRef}
      className="relative inline-flex items-center"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <button
        type="button"
        onClick={() => setPinned((p) => !p)}
        className={`inline-flex items-center gap-2 rounded-md px-2 py-1 -my-1 -mx-2 transition-colors ${
          pinned ? 'bg-slate-700/60' : 'hover:bg-slate-700/40'
        }`}
        title={pinned ? '클릭해 고정 해제' : '클릭해 고정'}
        aria-pressed={pinned}
      >
        <span
          className={`inline-block w-2 h-2 rounded-full ${overallColor} ${
            allHealthy ? 'animate-pulse' : ''
          }`}
        />
        <span className="text-sm text-slate-300">{overallLabel}</span>
      </button>

      {/* hover / pinned 시 4개 서비스 디테일 — header 아래로 펼침. */}
      {open && (
        <div className="absolute top-full right-0 mt-2 w-44 bg-slate-800 border border-slate-700 rounded-lg shadow-xl p-3 z-[60]">
          <p className="text-xs text-slate-500 mb-2">
            인프라 상태{pinned && <span className="text-sky-400 ml-1">· 고정됨</span>}
          </p>
          <ul className="space-y-1.5">
            {SERVICES.map((s) => {
              const ok = serviceStates[s.key];
              return (
                <li
                  key={s.key}
                  className="flex items-center justify-between text-xs"
                >
                  <span className="text-slate-300">{s.label}</span>
                  <span className="inline-flex items-center gap-1.5">
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        ok ? 'bg-emerald-400' : 'bg-rose-400'
                      }`}
                    />
                    <span className={ok ? 'text-emerald-400' : 'text-rose-400'}>
                      {ok ? 'OK' : 'Down'}
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
