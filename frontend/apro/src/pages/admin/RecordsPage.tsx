import {
  createColumnHelper,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table';
import { useMemo, useState } from 'react';

import { useRecords } from '@/api/record';
import Button from '@/components/ui/Button';
import Table from '@/components/ui/Table';
import type { ParkingStatus, RecordListItem } from '@/types/api';

import RecordDetailModal from './components/RecordDetailModal';

const STATUS_OPTIONS: { value: ParkingStatus | ''; label: string }[] = [
  { value: '', label: '전체' },
  { value: 'unassigned', label: '미배정' },
  { value: 'assigned', label: '배정' },
  { value: 'parked', label: '주차중' },
  { value: 'retrieve_requested', label: '출차요청' },
  { value: 'retrieved', label: '출차완료' },
];

const STATUS_LABEL: Record<ParkingStatus, { label: string; color: string }> = {
  unassigned: { label: '미배정', color: 'text-slate-400' },
  assigned: { label: '배정', color: 'text-sky-400' },
  parked: { label: '주차중', color: 'text-emerald-400' },
  retrieve_requested: { label: '출차요청', color: 'text-amber-400' },
  retrieved: { label: '출차완료', color: 'text-slate-400' },
};

const PAGE_SIZE = 20;

const columnHelper = createColumnHelper<RecordListItem>();

export default function RecordsPage() {
  // 페이지·필터 상태
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<ParkingStatus | ''>('');
  const [licensePlateInput, setLicensePlateInput] = useState('');
  const [appliedLicensePlate, setAppliedLicensePlate] = useState('');
  // 행 클릭 시 상세 모달에 전달할 record id.
  const [selectedRecordId, setSelectedRecordId] = useState<number | null>(null);

  // 쿼리 파라미터 shape 안정화 — undefined 가 들락날락 하면 react-query 키 해시가
  // 토글되며 React 19 + react-table v8 effect 체인과 겹쳐 dev 환경 freeze 가 재현된다.
  // 미지정은 undefined 대신 null 로 명시 (emergency 와 동일 패턴, api 레이어가 strip).
  const queryParams = useMemo<{
    page: number;
    size: number;
    status: ParkingStatus | null;
    license_plate: string | null;
  }>(
    () => ({
      page,
      size: PAGE_SIZE,
      status: status || null,
      license_plate: appliedLicensePlate || null,
    }),
    [page, status, appliedLicensePlate],
  );

  const { data, isLoading, error } = useRecords(queryParams);

  // data?.items 는 매 렌더 새 배열 → useReactTable 이 row model 을 매번 재계산.
  // 안정화해 react-table 의 internal effect 가 무한 재실행되지 않게 한다.
  const tableData = useMemo<RecordListItem[]>(
    () => data?.items ?? [],
    [data?.items],
  );

  const totalPages = useMemo(
    () => (data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1),
    [data],
  );

  const columns = useMemo(
    () => [
      columnHelper.accessor('record_id', {
        header: 'ID',
        cell: (info) => <span className="tabular-nums">{info.getValue()}</span>,
      }),
      columnHelper.accessor('license_plate', {
        header: '차량번호',
        cell: (info) => <span className="font-medium">{info.getValue()}</span>,
      }),
      columnHelper.accessor('slot_code', {
        header: '슬롯',
        cell: (info) => info.getValue() ?? <span className="text-slate-600">—</span>,
        // null('—') 은 항상 맨 뒤로 — 기본 정렬은 null 비교를 정의 안 해 위치가 들쭉날쭉.
        sortingFn: (a, b, columnId) => {
          const av = a.getValue<string | null>(columnId);
          const bv = b.getValue<string | null>(columnId);
          if (av == null && bv == null) return 0;
          if (av == null) return 1;
          if (bv == null) return -1;
          return av.localeCompare(bv);
        },
      }),
      columnHelper.accessor('parking_status', {
        header: '상태',
        cell: (info) => {
          const s = STATUS_LABEL[info.getValue()];
          return (
            <span
              className={`inline-block px-2 py-0.5 rounded-full bg-slate-700 text-xs font-semibold ${s.color}`}
            >
              {s.label}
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
    // 헤더 화살표 클릭 시 실제 행 정렬 활성 (현재 페이지 한정 — 전체 정렬은 BE 가 entry_time desc 로 기본 제공).
    getSortedRowModel: getSortedRowModel(),
  });

  const applySearch = () => {
    setPage(1);
    setAppliedLicensePlate(licensePlateInput.trim());
  };

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">주차 기록</h2>
        <span className="text-sm text-slate-400">총 {data?.total ?? 0}건</span>
      </header>

      {/* 필터 영역 */}
      <div className="bg-slate-800 border border-slate-700 rounded-xl p-4 flex flex-wrap gap-3 items-end">
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-400">상태</label>
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as ParkingStatus | '');
              setPage(1);
            }}
            className="h-10 bg-slate-700 border border-slate-600 rounded-lg px-3 text-sm text-white focus:outline-none focus:border-sky-500"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1 flex-1 min-w-[200px]">
          <label className="text-xs text-slate-400">차량번호 검색</label>
          <input
            type="text"
            value={licensePlateInput}
            onChange={(e) => setLicensePlateInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && applySearch()}
            placeholder="12가1234"
            className="h-10 bg-slate-700 border border-slate-600 rounded-lg px-3 text-sm text-white focus:outline-none focus:border-sky-500"
          />
        </div>

        <Button size="md" onClick={applySearch}>
          검색
        </Button>
      </div>

      {/* 테이블 — 에러 시 별도 카드로 명시. (그렇지 않으면 Table 이 "데이터 없음" 으로 잘못 표시) */}
      {error ? (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-10 text-center">
          <p className="text-rose-400 mb-1">조회에 실패했습니다</p>
          <p className="text-xs text-slate-500">
            잠시 후 다시 시도하거나 네트워크 상태를 확인해 주세요.
          </p>
        </div>
      ) : (
        <Table
          table={table}
          isLoading={isLoading}
          emptyMessage="조회된 기록이 없습니다."
          onRowClick={(row) => setSelectedRecordId(row.record_id)}
        />
      )}

      {selectedRecordId != null && (
        <RecordDetailModal
          recordId={selectedRecordId}
          onClose={() => setSelectedRecordId(null)}
        />
      )}

      {/* 페이지네이션 */}
      <div className="flex items-center justify-between text-sm text-slate-400">
        <span>
          {page} / {totalPages} 페이지
        </span>
        <div className="flex gap-2">
          <Button
            variant="secondary"
            size="md"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            이전
          </Button>
          <Button
            variant="secondary"
            size="md"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
          >
            다음
          </Button>
        </div>
      </div>
    </div>
  );
}
