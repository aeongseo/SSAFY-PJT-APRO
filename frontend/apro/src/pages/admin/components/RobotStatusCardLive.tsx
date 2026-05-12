// 개요 페이지용 로봇 상태 카드.
//
// 단일 로봇에 대해 실시간 위치/상태를 WS 로 구독하고 카드 형태로 표시한다.
// 카드 클릭 시 해당 로봇 상세 페이지로 이동.
import { useNavigate } from 'react-router-dom';

import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { RobotListItem, RobotStatus } from '@/types/api';

const STATUS_LABEL: Record<RobotStatus, { label: string; color: string; dot: string }> = {
  idle: { label: '대기', color: 'text-zinc-300', dot: 'bg-zinc-400' },
  moving: { label: '이동중', color: 'text-sky-400', dot: 'bg-sky-400' },
  moving_done: { label: '이동완료', color: 'text-sky-300', dot: 'bg-sky-300' },
  lifting: { label: '리프트중', color: 'text-amber-400', dot: 'bg-amber-400' },
  lifting_done: { label: '리프트완료', color: 'text-amber-300', dot: 'bg-amber-300' },
  lowering: { label: '하강중', color: 'text-amber-400', dot: 'bg-amber-400' },
  lowering_done: { label: '하강완료', color: 'text-amber-300', dot: 'bg-amber-300' },
  estop: { label: '비상정지', color: 'text-rose-400', dot: 'bg-rose-500' },
  offline: { label: '오프라인', color: 'text-zinc-500', dot: 'bg-zinc-600' },
};

interface Props {
  robot: RobotListItem;
}

export default function RobotStatusCardLive({ robot }: Props) {
  const navigate = useNavigate();
  const liveStatus = useRobotStatus(robot.robot_id);
  const liveLocation = useRobotLocation(robot.robot_id);

  // 실시간 우선, 폴백은 목록 조회 결과의 status.
  const currentStatus = liveStatus?.status ?? robot.status;
  const s = STATUS_LABEL[currentStatus];
  const carrying = usePairCarrying(currentStatus);

  return (
    <button
      onClick={() => navigate(`/admin/robots/${robot.robot_id}`)}
      className="text-left bg-zinc-900 border border-zinc-800 hover:border-sky-500/40 rounded-xl p-5 transition-colors"
    >
      <div className="flex items-center justify-between mb-3">
        <span className="text-lg font-bold text-white">{robot.robot_code}</span>
        <span className={`inline-flex items-center gap-1.5 text-xs ${s.color}`}>
          <span className={`w-2 h-2 rounded-full ${s.dot}`} />
          {s.label}
        </span>
      </div>

      <div className="flex items-center justify-between text-xs">
        <span className="text-zinc-500">
          {liveLocation ? (
            <span className="tabular-nums">
              ({liveLocation.pos_x.toFixed(1)}, {liveLocation.pos_y.toFixed(1)})
            </span>
          ) : (
            <span>위치 대기 중…</span>
          )}
        </span>
        {carrying && (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-400/10 text-amber-300 font-medium">
            🚗 차량 운반중
          </span>
        )}
      </div>
    </button>
  );
}
