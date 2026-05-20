// 특정 로봇의 최근/미해결 긴급 로그 목록 (RobotDetailPage 우측 카드).
//
// BE GET /emergency-logs?robot_id=...&resolved=false 호출 (Contract-first — 미구현 가능).
// 행 클릭 시 EmergencyLogModal 로 상세 표시.
import { useState } from 'react';

import { useEmergencyLogs } from '@/api/emergency';
import type { EmergencyLogItem, EmergencyReason } from '@/types/api';

import EmergencyLogModal from './EmergencyLogModal';

const REASON_LABEL: Record<EmergencyReason, string> = {
  sensor_error: '센서 오류',
  pair_disconnected: '페어 연결 끊김',
  alignment_failed: '정렬 실패',
  apriltag_timeout: 'AprilTag 타임아웃',
  path_deviation: '경로 이탈',
  manual_stop: '수동 정지',
};

interface Props {
  robotId: number;
  /** true 면 미해결만, false 면 전체. 기본 미해결. */
  unresolvedOnly?: boolean;
  /** 최대 표시 개수. 기본 5. */
  limit?: number;
}

export default function RobotEmergencyLogs({
  robotId,
  unresolvedOnly = true,
  limit = 5,
}: Props) {
  const params = unresolvedOnly
    ? { robot_id: robotId, resolved: false }
    : { robot_id: robotId };
  const { data, isLoading, error } = useEmergencyLogs(params);
  const [selectedLog, setSelectedLog] = useState<EmergencyLogItem | null>(null);

  if (error) {
    // BE 미구현 시 섹션 자체 숨김 (RobotDetailPage 가 다른 카드를 보여줌)
    return null;
  }

  const items = (data?.items ?? []).slice(0, limit);

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
      <p className="text-xs text-slate-500 mb-3">
        {unresolvedOnly ? '미해결 긴급 로그' : '최근 긴급 로그'}
      </p>

      {isLoading ? (
        <p className="text-xs text-slate-500">불러오는 중…</p>
      ) : items.length === 0 ? (
        <p className="text-xs text-slate-500">
          {unresolvedOnly ? '미해결 로그 없음' : '최근 로그 없음'}
        </p>
      ) : (
        <ul className="space-y-2">
          {items.map((log) => (
            <li key={log.id}>
              <button
                onClick={() => setSelectedLog(log)}
                className="w-full text-left bg-slate-700/50 hover:bg-slate-700 rounded-lg p-3 transition-colors"
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-sm font-semibold text-rose-300">
                    {REASON_LABEL[log.reason] ?? log.reason}
                  </span>
                  {log.resolved_at == null && (
                    <span className="text-[10px] text-rose-400 bg-rose-400/10 px-1.5 py-0.5 rounded-full">
                      미해결
                    </span>
                  )}
                </div>
                <time className="text-xs text-slate-500">
                  {new Date(log.occurred_at).toLocaleString('ko-KR')}
                </time>
              </button>
            </li>
          ))}
        </ul>
      )}

      {selectedLog && (
        <EmergencyLogModal log={selectedLog} onClose={() => setSelectedLog(null)} />
      )}
    </div>
  );
}
