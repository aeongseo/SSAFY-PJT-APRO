// 긴급 로그 상세 모달.
//
// EmergencyPage 행 클릭 시 표시되어 description / 시각 / 관련 task·robot id 등을
// 한눈에 보여준다. ESC 또는 배경 클릭으로 닫는다.
import { useEffect } from 'react';

import Button from '@/components/ui/Button';
import type { EmergencyLogItem, EmergencyReason } from '@/types/api';

const REASON_LABEL: Record<EmergencyReason, string> = {
  sensor_error: '센서 오류',
  pair_disconnected: '페어 연결 끊김',
  alignment_failed: '정렬 실패',
  apriltag_timeout: 'AprilTag 타임아웃',
  path_deviation: '경로 이탈',
  manual_stop: '수동 정지',
};

interface Props {
  log: EmergencyLogItem;
  onClose: () => void;
}

export default function EmergencyLogModal({ log, onClose }: Props) {
  // ESC 키로 닫기
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  const reasonLabel = REASON_LABEL[log.reason] ?? log.reason;
  const isResolved = log.resolved_at != null;

  return (
    <div
      className="fixed inset-0 bg-black/60 flex items-center justify-center p-4 z-50"
      onClick={onClose}
    >
      <div
        className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6 max-w-2xl w-full max-h-[90vh] overflow-auto"
        onClick={(e) => e.stopPropagation()}
      >
        <header className="flex items-start justify-between mb-5">
          <div>
            <p className="text-xs text-zinc-500 mb-1">긴급 로그 #{log.id}</p>
            <h2 className="text-2xl font-bold text-white">{reasonLabel}</h2>
          </div>
          {isResolved ? (
            <span className="text-xs font-semibold text-emerald-400 bg-emerald-400/10 px-3 py-1 rounded-full">
              복구됨
            </span>
          ) : (
            <span className="text-xs font-semibold text-rose-400 bg-rose-400/10 px-3 py-1 rounded-full">
              미해결
            </span>
          )}
        </header>

        <dl className="space-y-3 text-sm">
          <Row label="로봇">
            <span className="tabular-nums">#{log.robot_id}</span>
          </Row>
          <Row label="태스크">
            {log.task_id != null ? (
              <span className="tabular-nums">#{log.task_id}</span>
            ) : (
              <span className="text-zinc-500">—</span>
            )}
          </Row>
          <Row label="발생 시각">
            <span className="text-zinc-300">
              {new Date(log.occurred_at).toLocaleString('ko-KR')}
            </span>
          </Row>
          <Row label="복구 시각">
            {log.resolved_at ? (
              <span className="text-zinc-300">
                {new Date(log.resolved_at).toLocaleString('ko-KR')}
              </span>
            ) : (
              <span className="text-zinc-500">—</span>
            )}
          </Row>
          <Row label="설명">
            {log.description ? (
              <span className="text-zinc-200 whitespace-pre-wrap break-words">
                {log.description}
              </span>
            ) : (
              <span className="text-zinc-500">—</span>
            )}
          </Row>
        </dl>

        <div className="mt-6 flex justify-end">
          <Button variant="secondary" size="md" onClick={onClose}>
            닫기
          </Button>
        </div>
      </div>
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[80px_1fr] gap-3 items-baseline">
      <dt className="text-xs text-zinc-500">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
