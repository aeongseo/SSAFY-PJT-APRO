// 주차 기록 상세 모달.
//
// RecordsPage 행 클릭 시 표시. 기본 정보 + 부속 task 목록을 보여준다.
// ESC 또는 배경 클릭으로 닫힘.
// 같은 다이얼로그 패턴을 EmergencyLogModal 과 통일.
import { useEffect } from 'react';

import { useRecord } from '@/api/record';
import Button from '@/components/ui/Button';
import type { ParkingStatus, RecordTaskItem, TaskStatus, TaskType } from '@/types/api';

const STATUS_LABEL: Record<ParkingStatus, { label: string; color: string }> = {
  unassigned: { label: '미배정', color: 'text-slate-400' },
  assigned: { label: '배정', color: 'text-sky-400' },
  parked: { label: '주차중', color: 'text-emerald-400' },
  retrieve_requested: { label: '출차요청', color: 'text-amber-400' },
  retrieved: { label: '출차완료', color: 'text-slate-400' },
};

const TASK_TYPE_LABEL: Record<TaskType, string> = {
  move: '이동',
  lift: '리프트',
  lower: '하강',
};

const TASK_STATUS_LABEL: Record<TaskStatus, { label: string; color: string }> = {
  pending: { label: '대기', color: 'text-slate-400' },
  in_progress: { label: '진행', color: 'text-sky-400' },
  done: { label: '완료', color: 'text-emerald-400' },
  cancelled: { label: '취소', color: 'text-slate-500' },
};

interface Props {
  recordId: number;
  onClose: () => void;
}

export default function RecordDetailModal({ recordId, onClose }: Props) {
  // ESC 키로 닫기
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  // 주차 진행 중이면 task 가 추가될 수 있으므로 5초 간격 자동 갱신.
  const { data, isLoading, error } = useRecord(recordId, { refetchInterval: 5_000 });

  const statusInfo = data ? STATUS_LABEL[data.parking_status] : null;

  return (
    <div
      className="fixed inset-0 bg-black/60 flex items-center justify-center p-4 z-50"
      onClick={onClose}
    >
      <div
        className="bg-slate-800 border border-slate-700 rounded-2xl p-6 max-w-2xl w-full max-h-[90vh] overflow-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="flex items-start justify-between mb-5">
          <div>
            <p className="text-xs text-slate-500 mb-1">주차 기록 #{recordId}</p>
            <h2 className="text-2xl font-bold text-white">
              {data?.license_plate ?? '—'}
            </h2>
          </div>
          {statusInfo && (
            <span
              className={`text-xs font-semibold ${statusInfo.color} bg-slate-700 px-3 py-1 rounded-full`}
            >
              {statusInfo.label}
            </span>
          )}
        </header>

        {isLoading ? (
          <p className="text-sm text-slate-500">불러오는 중…</p>
        ) : error ? (
          <p className="text-sm text-rose-400">
            상세 정보를 불러올 수 없습니다.
          </p>
        ) : data ? (
          <>
            <dl className="space-y-3 text-sm">
              <Row label="슬롯">
                {data.slot_code ? (
                  <span className="text-slate-200 tabular-nums">{data.slot_code}</span>
                ) : (
                  <span className="text-slate-500">미배정</span>
                )}
              </Row>
              <Row label="입차 시각">
                {data.entry_time ? (
                  <span className="text-slate-300">
                    {new Date(data.entry_time).toLocaleString('ko-KR')}
                  </span>
                ) : (
                  <span className="text-slate-500">—</span>
                )}
              </Row>
              <Row label="출차 시각">
                {data.exit_time ? (
                  <span className="text-slate-300">
                    {new Date(data.exit_time).toLocaleString('ko-KR')}
                  </span>
                ) : (
                  <span className="text-slate-500">—</span>
                )}
              </Row>
            </dl>

            {/* Task 목록 */}
            <section className="mt-6">
              <h3 className="text-sm font-semibold text-slate-300 mb-3">
                태스크{' '}
                <span className="text-xs text-slate-500 font-normal">
                  ({data.tasks.length}개)
                </span>
              </h3>
              {data.tasks.length === 0 ? (
                <p className="text-sm text-slate-500">생성된 태스크가 없습니다.</p>
              ) : (
                <div className="rounded-xl border border-slate-700 overflow-hidden">
                  <table className="w-full text-sm table-fixed">
                    <thead className="bg-slate-700/50 text-xs text-slate-400">
                      <tr>
                        <th className="text-left font-medium px-3 py-2 w-12">#</th>
                        <th className="text-left font-medium px-3 py-2">종류</th>
                        <th className="text-left font-medium px-3 py-2">로봇</th>
                        <th className="text-left font-medium px-3 py-2">상태</th>
                        <th className="text-left font-medium px-3 py-2">시각</th>
                      </tr>
                    </thead>
                    <tbody>
                      {[...data.tasks]
                        .sort((a, b) => a.seq - b.seq)
                        .map((t) => (
                          <TaskRow key={t.task_id} task={t} />
                        ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        ) : null}

        <div className="mt-6 flex justify-end">
          <Button variant="secondary" size="md" onClick={onClose}>
            닫기
          </Button>
        </div>
      </div>
    </div>
  );
}

function TaskRow({ task }: { task: RecordTaskItem }) {
  const typeLabel = TASK_TYPE_LABEL[task.task_type] ?? task.task_type;
  const statusInfo = TASK_STATUS_LABEL[task.status];
  const time = task.completed_at ?? task.started_at;
  return (
    <tr className="border-t border-slate-700">
      <td className="px-3 py-2 text-slate-400 tabular-nums">{task.seq}</td>
      <td className="px-3 py-2 text-slate-200">
        {typeLabel}
        {task.destination && (
          <span className="text-slate-500 text-xs ml-1">({task.destination})</span>
        )}
      </td>
      <td className="px-3 py-2 text-slate-300 tabular-nums">#{task.robot_id}</td>
      <td className="px-3 py-2">
        <span className={`text-xs font-semibold ${statusInfo?.color ?? 'text-slate-400'}`}>
          {statusInfo?.label ?? task.status}
        </span>
      </td>
      <td className="px-3 py-2 text-slate-400 text-xs tabular-nums">
        {time ? new Date(time).toLocaleTimeString('ko-KR') : '—'}
      </td>
    </tr>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[80px_1fr] gap-3 items-baseline">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
