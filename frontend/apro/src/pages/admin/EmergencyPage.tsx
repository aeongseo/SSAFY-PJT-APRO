// 어드민 긴급 로그 페이지 — Contract-first.
//
// 예영 BE (GET /emergency-logs) 미구현 시 "BE 준비 중" 안내.
// 머지 후 자동으로 테이블 + 필터 표시.
import {
  createColumnHelper,
  getCoreRowModel,
  getSortedRowModel,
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

  // params 를 항상 동일한 shape 의 객체로 통일한다.
  // 이전엔 'all' 일 때 undefined 를 돌려줘 queryKey 가 ['emergency-logs', undefined] ↔
  // ['emergency-logs', { resolved: bool }] 사이로 토글되며 react-query 내부에서
  // 해시 안정성을 잃었고 (React 19 + react-table v8 의 effect 체인과 겹쳐 dev 환경
  // freeze 가 재현됐다). resolved 미지정은 명시적 null 로 표현한다.
  const params = useMemo<{ resolved: boolean | null }>(() => {
    if (filterResolved === 'open') return { resolved: false };
    if (filterResolved === 'resolved') return { resolved: true };
    return { resolved: null };
  }, [filterResolved]);

  const { data, isLoading, error } = useEmergencyLogs(params);

  // data?.items 는 매 렌더 새 배열 참조(`?? []` fallback) 가 되어 useReactTable 이
  // 매번 row model 을 재계산한다. items 식별자를 안정화해 react-table 의 internal
  // effect 가 무한 재실행되지 않도록 한다.
  const tableData = useMemo<EmergencyLogItem[]>(
    () => data?.items ?? [],
    [data?.items],
  );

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
          if (!v) return <span className="text-slate-600">—</span>;
          // 다른 셀과 동일한 text-sm. 길이만 truncate 처리.
          return (
            <span className="text-slate-300" title={v}>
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
            <span className="text-slate-600">—</span>
          );
        },
      }),
      columnHelper.accessor('occurred_at', {
        header: '발생 시각',
        cell: (info) => (
          <span className="text-slate-300 tabular-nums">
            {new Date(info.getValue()).toLocaleString('ko-KR')}
          </span>
        ),
      }),
      columnHelper.accessor('resolved_at', {
        header: '복구 시각',
        cell: (info) => {
          const v = info.getValue();
          if (v == null) {
            return (
              <span className="inline-block px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-400 text-xs font-semibold">
                미해결
              </span>
            );
          }
          return (
            <span className="text-slate-400 tabular-nums">
              {new Date(v).toLocaleString('ko-KR')}
            </span>
          );
        },
      }),
    ],
    [],
  );

  const table = useReactTable({
    data: tableData,
    columns,
    getCoreRowModel: getCoreRowModel(),
    // 헤더 화살표로 현재 페이지 행 정렬.
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">긴급 로그</h2>
        {data && (
          <span className="text-sm text-slate-400">총 {data.items.length}건</span>
        )}
      </header>

      {error ? (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-10 text-center">
          <p className="text-slate-400 mb-1">BE 준비 중</p>
          <p className="text-xs text-slate-600">
            GET /emergency-logs 엔드포인트가 아직 구현되지 않았습니다.
          </p>
        </div>
      ) : (
        <>
          {/* 필터 */}
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-4 flex gap-2">
            {(['all', 'open', 'resolved'] as const).map((v) => (
              <button
                key={v}
                onClick={() => setFilterResolved(v)}
                className={`px-3 py-1.5 rounded-lg text-sm border transition-colors ${
                  filterResolved === v
                    ? 'bg-sky-500/10 border-sky-500/40 text-sky-300'
                    : 'bg-slate-700 border-slate-600 text-slate-300 hover:bg-slate-600'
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
