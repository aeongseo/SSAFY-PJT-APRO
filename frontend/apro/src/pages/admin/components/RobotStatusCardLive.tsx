// 개요 페이지용 로봇 상태 카드.
//
// 단일 로봇에 대해 실시간 위치/상태를 WS 로 구독하고 카드 형태로 표시한다.
// 카드 클릭 시 해당 로봇 상세 페이지로 이동.
import { Truck } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { RobotListItem } from '@/types/api';

interface Props {
  robot: RobotListItem;
}

export default function RobotStatusCardLive({ robot }: Props) {
  const navigate = useNavigate();
  const liveStatus = useRobotStatus(robot.robot_id);
  const liveLocation = useRobotLocation(robot.robot_id);

  // 실시간 우선, 폴백은 목록 조회 결과의 status.
  const currentStatus = liveStatus?.status ?? robot.status;
  const s = ROBOT_STATUS_META[currentStatus];
  const carrying = usePairCarrying(currentStatus);

  return (
    <button
      onClick={() => navigate(`/admin/robots/${robot.robot_id}`)}
      className="text-left bg-slate-800 border border-slate-700 hover:border-sky-500/40 rounded-xl p-5 transition-colors"
    >
      <div className="flex items-center justify-between mb-3">
        <span className="text-lg font-bold text-white">{robot.robot_code}</span>
        <span className={`inline-flex items-center gap-1.5 text-xs ${s.text}`}>
          <span className={`w-2 h-2 rounded-full ${s.dot}`} />
          {s.label}
        </span>
      </div>

      <div className="flex items-center justify-between text-xs">
        <span className="text-slate-500">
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
            <Truck className="w-3 h-3" aria-hidden="true" />
            차량 운반중
          </span>
        )}
      </div>
    </button>
  );
}
