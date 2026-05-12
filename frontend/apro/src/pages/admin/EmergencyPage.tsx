// 어드민 긴급 로그 페이지 — Contract-first.
//
// 예영 BE (GET /emergency-logs) 미구현 시 "BE 준비 중" 안내.
// 머지 후 자동으로 테이블 + 필터 표시.
import {
  createColumnHelper,
  getCoreRowModel,
  useReactTable,
} from '@tanstack/react-table';
import { useMemo, useState } from 'react';

import { useEmergencyLogs } from '@/api/emergency';
import Table from '@/components/ui/Table';
import type { EmergencyLogItem, EmergencyReason } from '@/types/api';

import EmergencyLogModal from './components/EmergencyLogModal';

const REASON_LABEL: Record<EmergencyReason, string> = {
  sensor_error: '센서 오류',
  pair_disconnected: '페어 연결 끊김',
  alignment_failed: '정렬 실패',
  apriltag_timeout: 'AprilTag 타임아웃',
  path_deviation: '경로 이탈',
  manual_stop: '수동 정지',
};

const columnHelper = createColumnHelper<EmergencyLogItem>();

export default function EmergencyPage() {
  const [filterResolved, setFilterResolved] = useState<'all' | 'open' | 'resolved'>('all');
  const [selectedLog, setSelectedLog] = useState<EmergencyLogItem | null>(null);

  const params = useMemo(() => {
    if (filterResolved === 'open') return { resolved: false };
    if (filterResolved === 'resolved') return { resolved: true };
    return undefined;
  }, [filterResolved]);

  const { data, isLoading, error } = useEmergencyLogs(params);

  const columns = useMemo(
    () => [
      columnHelper.accessor('id', {
        header: 'ID',
        cell: (info) => <span className="tabular-nums">{info.getValue()}</span>,
      }),
      columnHelper.accessor('robot_id', {
        header: '로봇',
        cell: (info) => <span className="tabular-nums">#{info.getValue()}</span>,
      }),
      columnHelper.accessor('reason', {
        header: '사유',
        cell: (info) => REASON_LABEL[info.getValue()] ?? info.getValue(),
      }),
      columnHelper.accessor('description', {
        header: '설명',
        cell: (info) => {
          const v = info.getValue();
          if (!v) return <span className="text-zinc-600">—</span>;
          return (
            <span className="text-zinc-300 text-xs" title={v}>
              {v.length > 40 ? `${v.slice(0, 40)}…` : v}
            </span>
          );
        },
      }),
      columnHelper.accessor('task_id', {
        header: '태스크',
        cell: (info) => {
          const v = info.getValue();
          return v != null ? (
            <span className="tabular-nums">#{v}</span>
          ) : (
            <span className="text-zinc-600">—</span>
          );
        },
      }),
      columnHelper.accessor('occurred_at', {
        header: '발생 시각',
        cell: (info) => new Date(info.getValue()).toLocaleString('ko-KR'),
      }),
      columnHelper.accessor('resolved_at', {
        header: '복구 시각',
        cell: (info) => {
          const v = info.getValue();
          if (v == null) {
            return <span className="text-rose-400 text-xs font-semibold">미해결</span>;
          }
          return (
            <span className="text-zinc-400">
              {new Date(v).toLocaleString('ko-KR')}
            </span>
          );
        },
      }),
    ],
    [],
  );

  const table = useReactTable({
    data: data?.items ?? [],
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">긴급 로그</h2>
        {data && (
          <span className="text-sm text-zinc-400">총 {data.items.length}건</span>
        )}
      </header>

      {error ? (
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-10 text-center">
          <p className="text-zinc-400 mb-1">BE 준비 중</p>
          <p className="text-xs text-zinc-600">
            GET /emergency-logs 엔드포인트가 아직 구현되지 않았습니다.
          </p>
        </div>
      ) : (
        <>
          {/* 필터 */}
          <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-4 flex gap-2">
            {(['all', 'open', 'resolved'] as const).map((v) => (
              <button
                key={v}
                onClick={() => setFilterResolved(v)}
                className={`px-3 py-1.5 rounded-lg text-sm border transition-colors ${
                  filterResolved === v
                    ? 'bg-sky-500/10 border-sky-500/40 text-sky-300'
                    : 'bg-zinc-800 border-zinc-700 text-zinc-300 hover:bg-zinc-700'
                }`}
              >
                {v === 'all' ? '전체' : v === 'open' ? '미해결' : '복구됨'}
              </button>
            ))}
          </div>

          <Table
            table={table}
            isLoading={isLoading}
            emptyMessage="긴급 로그가 없습니다."
            onRowClick={(log) => setSelectedLog(log)}
          />
        </>
      )}

      {selectedLog && (
        <EmergencyLogModal log={selectedLog} onClose={() => setSelectedLog(null)} />
      )}
    </div>
  );
}
