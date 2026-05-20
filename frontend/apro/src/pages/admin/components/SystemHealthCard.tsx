// 개요 페이지 — 시스템 헬스 카드.
//
// 헤더의 HealthIndicator 가 컴팩트 dot+텍스트 라면, 이 카드는 4개 인프라 상태를 항상 노출하는
// 풀버전. 어드민 진입 시 한눈에 시스템 상태를 파악할 수 있게 한다.
//
// 데이터는 useHealth (5s 폴링).
import { CheckCircle2, XCircle } from 'lucide-react';

import { useHealth } from '@/api/health';

interface Service {
  key: 'db' | 'redis' | 'mqtt' | 'graph';
  label: string;
  description: string;
}

const SERVICES: Service[] = [
  { key: 'db', label: 'PostgreSQL', description: '주차 기록·슬롯·로봇 상태 영구 저장' },
  { key: 'redis', label: 'Redis', description: '캐시 / pub-sub 채널' },
  { key: 'mqtt', label: 'MQTT Broker', description: '로봇 ↔ 서버 실시간 메시지' },
  { key: 'graph', label: 'Graph', description: '경로 계산 그래프 로드' },
];

export default function SystemHealthCard() {
  const { data, isError, isLoading, dataUpdatedAt } = useHealth();

  const serviceStates = data
    ? {
        db: data.db_connected,
        redis: data.redis_connected,
        mqtt: data.mqtt_connected,
        graph: data.graph_loaded,
      }
    : null;
  const allOk = serviceStates
    ? SERVICES.every((s) => serviceStates[s.key])
    : false;
  const downCount = serviceStates
    ? SERVICES.filter((s) => !serviceStates[s.key]).length
    : 0;

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
      <header className="flex items-center justify-between mb-4">
        <h3 className="text-base font-semibold text-white">시스템 헬스</h3>
        {data && (
          <span
            className={`inline-flex items-center gap-1.5 text-xs px-2 py-0.5 rounded-full ${
              allOk
                ? 'bg-emerald-500/15 text-emerald-400'
                : 'bg-amber-500/15 text-amber-400'
            }`}
          >
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                allOk ? 'bg-emerald-400' : 'bg-amber-400'
              }`}
            />
            {allOk ? '정상' : `${downCount}개 장애`}
          </span>
        )}
      </header>

      {isLoading && !data ? (
        <p className="text-sm text-slate-500">상태 확인 중…</p>
      ) : isError && !data ? (
        <p className="text-sm text-rose-400">헬스 응답을 가져오지 못했습니다.</p>
      ) : serviceStates ? (
        <ul className="space-y-2.5">
          {SERVICES.map((s) => {
            const ok = serviceStates[s.key];
            return (
              <li
                key={s.key}
                className="flex items-center justify-between gap-3 py-1.5 px-2 -mx-2 rounded-md"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium text-white">{s.label}</p>
                  <p className="text-xs text-slate-500 truncate">{s.description}</p>
                </div>
                {ok ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-400 shrink-0">
                    <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                    OK
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-400 shrink-0">
                    <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                    Down
                  </span>
                )}
              </li>
            );
          })}
        </ul>
      ) : null}

      {dataUpdatedAt > 0 && (
        <p className="mt-3 text-[10px] text-slate-600 text-right tabular-nums">
          최근 확인 {new Date(dataUpdatedAt).toLocaleTimeString('ko-KR', { hour12: false })}
        </p>
      )}
    </div>
  );
}
