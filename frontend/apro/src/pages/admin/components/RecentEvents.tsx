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
  const { data, isLoading, error } = useRecords({ size: 10 });

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
      <h3 className="text-base font-semibold text-white mb-4">최근 이벤트</h3>

      {isLoading && <p className="text-sm text-slate-500">불러오는 중…</p>}
      {error && <p className="text-sm text-rose-400">불러올 수 없습니다.</p>}

      {data && data.items.length === 0 && (
        <p className="text-sm text-slate-500">최근 이벤트가 없습니다.</p>
      )}

      {data && data.items.length > 0 && (
        <ul className="divide-y divide-slate-800">
          {data.items.map((it) => {
            const status = STATUS_LABEL[it.parking_status];
            return (
              <li
                key={it.record_id}
                className="py-3 flex items-center justify-between text-sm"
              >
                <div className="flex items-center gap-3">
                  <span className={`text-xs font-semibold ${status.color}`}>
                    {status.label}
                  </span>
                  <span className="text-white tabular-nums">{it.license_plate}</span>
                </div>
                <span className="text-slate-500">{it.slot_code ?? '—'}</span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
