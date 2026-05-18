import {
  createColumnHelper,
  getCoreRowModel,
  useReactTable,
} from '@tanstack/react-table';
import { useMemo, useState } from 'react';

import { useRecords } from '@/api/record';
import Button from '@/components/ui/Button';
import Table from '@/components/ui/Table';
import type { ParkingStatus, RecordListItem } from '@/types/api';

const STATUS_OPTIONS: { value: ParkingStatus | ''; label: string }[] = [
  { value: '', label: '전체' },
  { value: 'unassigned', label: '미배정' },
  { value: 'assigned', label: '배정' },
  { value: 'parked', label: '주차중' },
  { value: 'retrieve_requested', label: '출차요청' },
  { value: 'retrieved', label: '출차완료' },
];

const STATUS_LABEL: Record<ParkingStatus, { label: string; color: string }> = {
  unassigned: { label: '미배정', color: 'text-zinc-400' },
  assigned: { label: '배정', color: 'text-sky-400' },
  parked: { label: '주차중', color: 'text-emerald-400' },
  retrieve_requested: { label: '출차요청', color: 'text-amber-400' },
  retrieved: { label: '출차완료', color: 'text-zinc-400' },
};

const PAGE_SIZE = 20;

const columnHelper = createColumnHelper<RecordListItem>();

export default function RecordsPage() {
  // 페이지·필터 상태
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<ParkingStatus | ''>('');
  const [licensePlateInput, setLicensePlateInput] = useState('');
  const [appliedLicensePlate, setAppliedLicensePlate] = useState('');

  const queryParams = useMemo(
    () => ({
      page,
      size: PAGE_SIZE,
      status: status || undefined,
      license_plate: appliedLicensePlate || undefined,
    }),
    [page, status, appliedLicensePlate],
  );

  const { data, isLoading, error } = useRecords(queryParams);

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
        cell: (info) => info.getValue() ?? <span className="text-zinc-600">—</span>,
      }),
      columnHelper.accessor('parking_status', {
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
    data: data?.items ?? [],
    columns,
    getCoreRowModel: getCoreRowModel(),
  });

  const applySearch = () => {
    setPage(1);
    setAppliedLicensePlate(licensePlateInput.trim());
  };

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">주차 기록</h2>
        <span className="text-sm text-zinc-400">총 {data?.total ?? 0}건</span>
      </header>

      {/* 필터 영역 */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-4 flex flex-wrap gap-3 items-end">
        <div className="flex flex-col gap-1">
          <label className="text-xs text-zinc-400">상태</label>
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as ParkingStatus | '');
              setPage(1);
            }}
            className="h-10 bg-zinc-800 border border-zinc-700 rounded-lg px-3 text-sm text-white focus:outline-none focus:border-sky-500"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1 flex-1 min-w-[200px]">
          <label className="text-xs text-zinc-400">차량번호 검색</label>
          <input
            type="text"
            value={licensePlateInput}
            onChange={(e) => setLicensePlateInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && applySearch()}
            placeholder="12가1234"
            className="h-10 bg-zinc-800 border border-zinc-700 rounded-lg px-3 text-sm text-white focus:outline-none focus:border-sky-500"
          />
        </div>

        <Button size="md" onClick={applySearch}>
          검색
        </Button>
      </div>

      {/* 테이블 — 에러 시 별도 카드로 명시. (그렇지 않으면 Table 이 "데이터 없음" 으로 잘못 표시) */}
      {error ? (
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-10 text-center">
          <p className="text-rose-400 mb-1">조회에 실패했습니다</p>
          <p className="text-xs text-zinc-500">
            잠시 후 다시 시도하거나 네트워크 상태를 확인해 주세요.
          </p>
        </div>
      ) : (
        <Table table={table} isLoading={isLoading} emptyMessage="조회된 기록이 없습니다." />
      )}

      {/* 페이지네이션 */}
      <div className="flex items-center justify-between text-sm text-zinc-400">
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
