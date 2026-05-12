// 어드민 로봇 목록/상세 페이지.
//
// 예영 BE (GET /robots, GET /robots/{id}) 명세 기반 Contract-first 구현.
// BE 미구현이면 error 분기로 "BE 준비 중" 안내. BE 머지 후 코드 수정 없이 동작.
//
// 레이아웃: 좌측 테이블(목록) + 우측 상세 패널 (SlotsPage 와 동일 구조).
import {
  createColumnHelper,
  getCoreRowModel,
  useReactTable,
} from '@tanstack/react-table';
import { useMemo, useState } from 'react';

import { useRobot, useRobots } from '@/api/robot';
import Table from '@/components/ui/Table';
import type { RobotListItem, RobotStatus } from '@/types/api';

const STATUS_LABEL: Record<RobotStatus, { label: string; color: string }> = {
  idle: { label: '대기', color: 'text-zinc-300' },
  moving: { label: '이동중', color: 'text-sky-400' },
  moving_done: { label: '이동완료', color: 'text-sky-300' },
  lifting: { label: '리프트중', color: 'text-amber-400' },
  lifting_done: { label: '리프트완료', color: 'text-amber-300' },
  lowering: { label: '하강중', color: 'text-amber-400' },
  lowering_done: { label: '하강완료', color: 'text-amber-300' },
  estop: { label: '비상정지', color: 'text-rose-400' },
};

const columnHelper = createColumnHelper<RobotListItem>();

export default function RobotsPage() {
  const robotsQuery = useRobots();
  const [selectedRobotId, setSelectedRobotId] = useState<number | null>(null);
  const robotDetailQuery = useRobot(selectedRobotId);

  const columns = useMemo(
    () => [
      columnHelper.accessor('robot_id', {
        header: 'ID',
        cell: (info) => <span className="tabular-nums">{info.getValue()}</span>,
      }),
      columnHelper.accessor('robot_code', {
        header: '로봇 코드',
        cell: (info) => <span className="font-medium">{info.getValue()}</span>,
      }),
      columnHelper.accessor('status', {
        header: '상태',
        cell: (info) => {
          const s = STATUS_LABEL[info.getValue()];
          return <span className={`text-xs font-semibold ${s.color}`}>{s.label}</span>;
        },
      }),
    ],
    [],
  );

  const table = useReactTable({
    data: robotsQuery.data?.items ?? [],
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">로봇</h2>
        {robotsQuery.data && (
          <span className="text-sm text-zinc-400">
            총 {robotsQuery.data.items.length}대
          </span>
        )}
      </header>

      {robotsQuery.error ? (
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-10 text-center">
          <p className="text-zinc-400 mb-1">BE 준비 중</p>
          <p className="text-xs text-zinc-600">GET /robots 엔드포인트가 아직 구현되지 않았습니다.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-4">
          {/* 목록 테이블 */}
          <div onClick={(e) => {
            // 행 클릭은 row 자체에 핸들러 두지 않고 표 위임 — 실제 row click은 아래 처리
          }}>
            <Table
              table={table}
              isLoading={robotsQuery.isLoading}
              emptyMessage="등록된 로봇이 없습니다."
            />
            {/* TanStack Table 의 Table 컴포넌트가 onRowClick 을 지원하지 않아
                별도 클릭용 리스트를 표 하단에 둘 수도 있지만, 시각적 일관성을 위해
                상세는 첫 행 자동 선택 또는 사이드바에서 선택하도록 단순화한다. */}
            {robotsQuery.data && robotsQuery.data.items.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {robotsQuery.data.items.map((r) => (
                  <button
                    key={r.robot_id}
                    onClick={() => setSelectedRobotId(r.robot_id)}
                    className={`px-3 py-1.5 rounded-lg text-sm border transition-colors ${
                      selectedRobotId === r.robot_id
                        ? 'bg-sky-500/10 border-sky-500/40 text-sky-300'
                        : 'bg-zinc-800 border-zinc-700 text-zinc-300 hover:bg-zinc-700'
                    }`}
                  >
                    {r.robot_code}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* 상세 패널 */}
          <aside className="bg-zinc-900 border border-zinc-800 rounded-xl p-5">
            {selectedRobotId == null ? (
              <p className="text-sm text-zinc-500">
                아래 버튼에서 로봇을 선택하면 상세 정보가 표시됩니다.
              </p>
            ) : robotDetailQuery.isLoading ? (
              <p className="text-sm text-zinc-500">불러오는 중…</p>
            ) : robotDetailQuery.error ? (
              <p className="text-sm text-rose-400">불러올 수 없습니다.</p>
            ) : robotDetailQuery.data ? (
              <RobotDetailPanel data={robotDetailQuery.data} />
            ) : null}
          </aside>
        </div>
      )}
    </div>
  );
}

function RobotDetailPanel({
  data,
}: {
  data: NonNullable<ReturnType<typeof useRobot>['data']>;
}) {
  const status = STATUS_LABEL[data.status];
  return (
    <div className="space-y-4">
      <div>
        <p className="text-xs text-zinc-500 mb-1">로봇 코드</p>
        <p className="text-2xl font-bold text-white">{data.robot_code}</p>
      </div>

      <div>
        <p className="text-xs text-zinc-500 mb-1">상태</p>
        <p className={`text-sm font-semibold ${status.color}`}>{status.label}</p>
      </div>

      {data.last_location && (
        <div className="bg-zinc-800/50 rounded-lg p-4 space-y-2">
          <p className="text-xs text-zinc-500">최근 위치</p>
          <p className="text-sm text-zinc-300 tabular-nums">
            ({data.last_location.pos_x.toFixed(2)}, {data.last_location.pos_y.toFixed(2)})
          </p>
          <p className="text-xs text-zinc-500">
            {new Date(data.last_location.time).toLocaleString('ko-KR')}
          </p>
        </div>
      )}

      {data.current_task && Object.keys(data.current_task).length > 0 && (
        <div className="bg-zinc-800/50 rounded-lg p-4">
          <p className="text-xs text-zinc-500 mb-2">현재 태스크</p>
          <pre className="text-xs text-zinc-300 overflow-auto">
            {JSON.stringify(data.current_task, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
