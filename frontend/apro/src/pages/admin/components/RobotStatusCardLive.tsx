// 개요 페이지용 로봇 상태 카드 (강화판).
//
// 한 로봇의 모든 운영 정보를 한 카드에 응축:
//   - 코드 + 현재 상태(라벨/색)
//   - 좌표 (실시간)
//   - 배터리 (mock — Phase A 의 robotMock)
//   - heartbeat (마지막 통신 시각, 30s+ 끊기면 offline)
//   - 활성 태스크 요약 (진행중 + 대기 건수)
//   - 운반중 뱃지
// 카드 클릭 → 해당 로봇 상세 페이지로 이동.
import { Battery, Loader2, Radio, RadioTower, Truck } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { useTasks } from '@/api/task';
import { BATTERY_TEXT_CLASS, batteryTone, getRobotMock } from '@/constants/robotMock';
import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import { useRobotHeartbeat } from '@/hooks/heartbeatStore';
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { RobotListItem, TaskType } from '@/types/api';

const TASK_TYPE_LABEL: Record<TaskType, string> = {
  move: '이동',
  lift: '리프트',
  lower: '하강',
};

interface Props {
  robot: RobotListItem;
}

export default function RobotStatusCardLive({ robot }: Props) {
  const navigate = useNavigate();
  const liveStatus = useRobotStatus(robot.robot_id);
  const liveLocation = useRobotLocation(robot.robot_id);
  const heartbeat = useRobotHeartbeat(robot.robot_id);
  const tasksQuery = useTasks({ robot_id: robot.robot_id });
  const mock = getRobotMock(robot.robot_id);

  // 실시간 우선, 폴백은 목록 조회 결과의 status.
  const currentStatus = liveStatus?.status ?? robot.status;
  // heartbeat 끊긴 경우 offline 으로 시각화 (BE status 가 idle 이어도 통신 불가는 별도 정보).
  const effectiveStatus = !heartbeat.isOnline && heartbeat.lastSeenAt
    ? 'offline'
    : currentStatus;
  const s = ROBOT_STATUS_META[effectiveStatus];
  const carrying = usePairCarrying(currentStatus);

  // 활성 태스크 — pending + in_progress 만 필터.
  const robotTasks = tasksQuery.data?.items ?? [];
  const inProgress = robotTasks.find((t) => t.status === 'in_progress');
  const pendingCount = robotTasks.filter((t) => t.status === 'pending').length;

  // heartbeat 표시 텍스트.
  const heartbeatText = !heartbeat.lastSeenAt
    ? '신호 없음'
    : heartbeat.isOnline
      ? heartbeat.secondsSinceLast! < 5
        ? '방금 전'
        : `${heartbeat.secondsSinceLast}초 전`
      : `${heartbeat.secondsSinceLast}초 전 (offline)`;

  return (
    <button
      onClick={() => navigate(`/admin/robots/${robot.robot_id}`)}
      className="text-left bg-slate-800 border border-slate-700 hover:border-sky-500/40 rounded-xl p-5 transition-colors flex flex-col gap-3"
    >
      {/* 1행: 코드 + 상태 */}
      <div className="flex items-center justify-between">
        <span className="text-lg font-bold text-white">{robot.robot_code}</span>
        <span className={`inline-flex items-center gap-1.5 text-xs ${s.text}`}>
          <span className={`w-2 h-2 rounded-full ${s.dot}`} />
          {s.label}
        </span>
      </div>

      {/* 2행: 배터리 · heartbeat · 좌표 */}
      <div className="flex items-center justify-between text-xs text-slate-400">
        <div className="inline-flex items-center gap-3">
          {mock && (
            <span
              className={`inline-flex items-center gap-1 ${BATTERY_TEXT_CLASS[batteryTone(mock.battery)]}`}
              title="배터리"
            >
              <Battery className="w-3.5 h-3.5" aria-hidden="true" />
              <span className="tabular-nums font-semibold">{mock.battery}%</span>
            </span>
          )}
          <span
            className={`inline-flex items-center gap-1 ${heartbeat.isOnline ? 'text-emerald-400' : heartbeat.lastSeenAt ? 'text-rose-400' : 'text-slate-500'}`}
            title="마지막 통신 시각"
          >
            {heartbeat.isOnline ? (
              <RadioTower className="w-3.5 h-3.5" aria-hidden="true" />
            ) : (
              <Radio className="w-3.5 h-3.5" aria-hidden="true" />
            )}
            <span className="tabular-nums">{heartbeatText}</span>
          </span>
        </div>
        <span className="text-slate-500 tabular-nums">
          {liveLocation ? (
            <>({liveLocation.pos_x.toFixed(1)}, {liveLocation.pos_y.toFixed(1)})</>
          ) : (
            '위치 대기'
          )}
        </span>
      </div>

      {/* 3행: 활성 태스크 요약 (구분선 위에) */}
      <div className="border-t border-slate-700 pt-3 flex items-center justify-between gap-3">
        {inProgress ? (
          <span className="inline-flex items-center gap-1.5 text-sm text-sky-400 min-w-0">
            <Loader2 className="w-3.5 h-3.5 shrink-0 animate-spin" aria-hidden="true" />
            <span className="font-medium">
              {TASK_TYPE_LABEL[inProgress.task_type] ?? inProgress.task_type}
            </span>
            <span className="text-xs text-slate-500 tabular-nums">
              #{inProgress.task_id}
              {inProgress.record_id != null && ` · 기록 #${inProgress.record_id}`}
            </span>
          </span>
        ) : pendingCount > 0 ? (
          <span className="text-sm text-slate-400">대기 중</span>
        ) : (
          <span className="text-sm text-slate-500">유휴</span>
        )}
        <div className="flex items-center gap-2 shrink-0">
          {pendingCount > 0 && (
            <span className="text-xs text-slate-500 tabular-nums">
              대기 {pendingCount}건
            </span>
          )}
          {carrying && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-400/10 text-amber-300 font-medium text-xs">
              <Truck className="w-3 h-3" aria-hidden="true" />
              운반중
            </span>
          )}
        </div>
      </div>
    </button>
  );
}
