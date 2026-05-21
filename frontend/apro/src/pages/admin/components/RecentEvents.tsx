// 최근 이벤트 — 개요 페이지 풀폭 카드.
//
// 시간대별 차트가 제거되면서 이 카드가 개요 하단 전체를 차지하게 되었다.
// 더 많은 행 (size=30) 을 한 번에 보여주는 단순 list — 페이지네이션 없음.
// 풀폭이라 status / license / slot 외에 record_id 도 함께 노출해 운영자 추적성 향상.
import { useRecords } from '@/api/record';
import type { ParkingStatus } from '@/types/api';

const STATUS_LABEL: Record<ParkingStatus, { label: string; color: string }> = {
  unassigned: { label: '미배정', color: 'text-slate-400' },
  assigned: { label: '배정', color: 'text-sky-400' },
  parked: { label: '주차중', color: 'text-emerald-400' },
  retrieve_requested: { label: '출차요청', color: 'text-amber-400' },
  retrieved: { label: '출차완료', color: 'text-slate-400' },
};

export default function RecentEvents() {
  // size=30 — list 단일 호출이라 cheap. detail 보강은 안 함 (entry_time 등 불필요).
  const { data, isLoading, error } = useRecords({ size: 30 });

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
      <header className="flex items-baseline justify-between mb-4">
        <h3 className="text-base font-semibold text-white">최근 이벤트</h3>
        {data && (
          <span className="text-xs text-slate-500">
            최근 {data.items.length}건 표시 · 총 {data.total}건
          </span>
        )}
      </header>

      {isLoading && <p className="text-sm text-slate-500">불러오는 중…</p>}
      {error && <p className="text-sm text-rose-400">불러올 수 없습니다.</p>}

      {data && data.items.length === 0 && (
        <p className="text-sm text-slate-500">최근 이벤트가 없습니다.</p>
      )}

      {data && data.items.length > 0 && (
        <ul className="divide-y divide-slate-700/60">
          {data.items.map((it) => {
            const status = STATUS_LABEL[it.parking_status];
            return (
              <li
                key={it.record_id}
                className="py-2.5 grid grid-cols-[6rem_5rem_1fr_auto] items-center gap-3 text-sm"
              >
                <span className={`text-xs font-semibold ${status.color}`}>
                  {status.label}
                </span>
                <span className="text-slate-500 tabular-nums text-xs">
                  #{it.record_id}
                </span>
                <span className="text-white tabular-nums truncate">
                  {it.license_plate}
                </span>
                <span className="text-slate-400 tabular-nums text-xs">
                  {it.slot_code ?? '—'}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
