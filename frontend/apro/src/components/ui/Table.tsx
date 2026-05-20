// TanStack Table v8 기반 공유 테이블 UI.
//
// 데이터·컬럼은 호출자가 useReactTable 로 만들어서 prop 으로 전달한다.
// 디자인은 다크 톤 Tailwind. 정렬 표시, 빈 상태, 로딩 상태 처리.
import { flexRender, type Table as TanstackTable } from '@tanstack/react-table';
import type { ReactNode } from 'react';

import { cn } from '@/lib/utils';

interface Props<T> {
  table: TanstackTable<T>;
  isLoading?: boolean;
  emptyMessage?: ReactNode;
  className?: string;
  /** 행 클릭 핸들러. 제공 시 cursor: pointer 적용. */
  onRowClick?: (row: T) => void;
}

export default function Table<T>({
  table,
  isLoading,
  emptyMessage,
  className,
  onRowClick,
}: Props<T>) {
  const rows = table.getRowModel().rows;

  return (
    <div className={cn('bg-slate-800 border border-slate-700 rounded-xl overflow-hidden', className)}>
      {/* table-fixed: 컬럼 폭을 첫 렌더 기준으로 고정 → 정렬·필터 후 콘텐츠 길이 변화로
          컬럼이 들쭉날쭉 재배치되는 현상 방지. 컬럼별 폭은 Tanstack column.size 로 지정. */}
      <table className="w-full text-sm table-fixed">
        <thead className="bg-slate-700/50">
          {table.getHeaderGroups().map((hg) => (
            <tr key={hg.id}>
              {hg.headers.map((header) => {
                const canSort = header.column.getCanSort();
                const sortDir = header.column.getIsSorted();
                return (
                  <th
                    key={header.id}
                    className={cn(
                      'text-left font-semibold text-slate-300 px-4 py-3 select-none',
                      canSort && 'cursor-pointer hover:text-white',
                    )}
                    onClick={canSort ? header.column.getToggleSortingHandler() : undefined}
                  >
                    <span className="inline-flex items-center gap-1">
                      {flexRender(header.column.columnDef.header, header.getContext())}
                      {sortDir === 'asc' && '▲'}
                      {sortDir === 'desc' && '▼'}
                    </span>
                  </th>
                );
              })}
            </tr>
          ))}
        </thead>

        <tbody>
          {isLoading ? (
            <tr>
              <td colSpan={table.getAllColumns().length} className="text-center py-10 text-slate-500">
                불러오는 중…
              </td>
            </tr>
          ) : rows.length === 0 ? (
            <tr>
              <td colSpan={table.getAllColumns().length} className="text-center py-10 text-slate-500">
                {emptyMessage ?? '데이터가 없습니다.'}
              </td>
            </tr>
          ) : (
            rows.map((row) => (
              <tr
                key={row.id}
                onClick={onRowClick ? () => onRowClick(row.original) : undefined}
                className={cn(
                  'border-t border-slate-700 hover:bg-slate-700/40',
                  onRowClick && 'cursor-pointer',
                )}
              >
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id} className="px-4 py-3 text-slate-200">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
