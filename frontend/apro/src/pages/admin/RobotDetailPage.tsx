// 로봇 상세 페이지 — /admin/robots/:id
//
// 한 로봇의 모든 정보를 시각적으로 응축:
//   1행: 현황 카드 (큰 status, 배터리 게이지, heartbeat, 좌표/heading) + 미니맵
//   2행: 제어 + 페어 파트너 + 미해결 긴급 (3-col)
//   3행: 상태 이력 타임라인 (full width)
//
// 배터리는 Phase A robotMock (BE DB 컬럼 없음), heartbeat 는 heartbeatStore 활용.
import { Battery, ChevronLeft, Loader2, Radio, RadioTower, Truck } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';

import { useRobot } from '@/api/robot';
import { useTasks } from '@/api/task';
import {
  BATTERY_BG_CLASS,
  BATTERY_TEXT_CLASS,
  batteryTone,
  getRobotMock,
} from '@/constants/robotMock';
import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import { useRobotHeartbeat } from '@/hooks/heartbeatStore';
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { TaskType } from '@/types/api';

import RobotControls from './components/RobotControls';
import RobotEmergencyLogs from './components/RobotEmergencyLogs';
import RobotLocationMiniMap from './components/RobotLocationMiniMap';
import RobotStatusTimeline from './components/RobotStatusTimeline';

const TASK_TYPE_LABEL: Record<TaskType, string> = {
  move: '이동',
  lift: '리프트',
  lower: '하강',
};

export default function RobotDetailPage() {
  const { robotId: robotIdParam } = useParams();
  const robotId = robotIdParam ? Number(robotIdParam) : null;

  const robotQuery = useRobot(robotId);
  const liveLocation = useRobotLocation(robotId);
  const liveStatus = useRobotStatus(robotId);
  const heartbeat = useRobotHeartbeat(robotId);
  const tasksQuery = useTasks({ robot_id: robotId });

  const robot = robotQuery.data;
  const currentStatus = liveStatus?.status ?? robot?.status;
  // 모든 hook 호출은 early return 보다 위에 와야 한다 (react-hooks/rules-of-hooks).
  const carrying = usePairCarrying(currentStatus);
  const mock = robotId != null ? getRobotMock(robotId) : null;

  // 활성 태스크 — pending + in_progress
  const robotTasks = tasksQuery.data?.items ?? [];
  const inProgressTask = robotTasks.find((t) => t.status === 'in_progress');
  const pendingTasks = robotTasks.filter((t) => t.status === 'pending');

  if (robotId == null || Number.isNaN(robotId)) {
    return <p className="text-slate-400">잘못된 로봇 ID 입니다.</p>;
  }

  const statusInfo = currentStatus ? ROBOT_STATUS_META[currentStatus] : null;

  const heartbeatText = !heartbeat.lastSeenAt
    ? '신호 없음'
    : heartbeat.isOnline
      ? heartbeat.secondsSinceLast! < 5
        ? '방금 전'
        : `${heartbeat.secondsSinceLast}초 전`
      : `${heartbeat.secondsSinceLast}초 전 (offline)`;

  return (
    <div className="space-y-4">
      <header className="space-y-2">
        <Link
          to="/admin/robots"
          className="text-sm text-slate-400 hover:text-white inline-flex items-center gap-1"
        >
          <ChevronLeft className="w-4 h-4" aria-hidden="true" />
          로봇 목록
        </Link>
        <div className="flex items-baseline justify-between">
          <h2 className="text-2xl font-bold text-white">
            {robot?.robot_code ?? `로봇 #${robotId}`}
          </h2>
          {mock && (
            <span className="text-xs text-slate-500 tabular-nums">
              펌웨어 {mock.firmware}
            </span>
          )}
        </div>
      </header>

      {robotQuery.error ? (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-10 text-center">
          <p className="text-slate-400 mb-1">BE 준비 중</p>
          <p className="text-xs text-slate-600">
            GET /robots/{robotId} 엔드포인트가 아직 구현되지 않았습니다.
          </p>
        </div>
      ) : robotQuery.isLoading ? (
        <p className="text-sm text-slate-500">불러오는 중…</p>
      ) : robot ? (
        <>
          {/* 1행: 현황 (좌 1fr) + 미니맵 (우 320px) */}
          <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-4">
            <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 space-y-5">
              {/* 상단: 큰 상태 + 운반중 뱃지 */}
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs text-slate-500 mb-1">현재 상태</p>
                  {statusInfo ? (
                    <p className={`text-3xl font-bold ${statusInfo.text}`}>
                      {statusInfo.label}
                    </p>
                  ) : (
                    <p className="text-3xl font-bold text-slate-500">—</p>
                  )}
                </div>
                {carrying && (
                  <span className="inline-flex items-center gap-1.5 text-sm text-amber-300 bg-amber-400/10 px-3 py-1.5 rounded-full font-semibold">
                    <Truck className="w-4 h-4" aria-hidden="true" />
                    차량 운반중
                  </span>
                )}
              </div>

              {/* 배터리 게이지 (mock) */}
              {mock && (
                <div>
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
                      <Battery className="w-3.5 h-3.5" aria-hidden="true" />
                      배터리
                    </span>
                    <span
                      className={`text-sm font-bold tabular-nums ${BATTERY_TEXT_CLASS[batteryTone(mock.battery)]}`}
                    >
                      {mock.battery}%
                    </span>
                  </div>
                  <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all ${BATTERY_BG_CLASS[batteryTone(mock.battery)]}`}
                      style={{ width: `${mock.battery}%` }}
                    />
                  </div>
                </div>
              )}

              {/* heartbeat + 좌표 grid */}
              <div className="grid grid-cols-2 gap-4 pt-1 border-t border-slate-700/60 pt-4">
                <div>
                  <p className="text-xs text-slate-500 mb-1">마지막 통신</p>
                  <p
                    className={`text-sm font-medium inline-flex items-center gap-1.5 ${
                      heartbeat.isOnline
                        ? 'text-emerald-400'
                        : heartbeat.lastSeenAt
                          ? 'text-rose-400'
                          : 'text-slate-500'
                    }`}
                  >
                    {heartbeat.isOnline ? (
                      <RadioTower className="w-4 h-4" aria-hidden="true" />
                    ) : (
                      <Radio className="w-4 h-4" aria-hidden="true" />
                    )}
                    {heartbeatText}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500 mb-1">실시간 위치</p>
                  {liveLocation ? (
                    <p className="text-sm text-slate-200 tabular-nums">
                      ({liveLocation.pos_x.toFixed(2)}, {liveLocation.pos_y.toFixed(2)})
                      <span className="text-xs text-slate-500 ml-2">
                        {(liveLocation.heading * 57.2958).toFixed(0)}°
                      </span>
                    </p>
                  ) : (
                    <p className="text-sm text-slate-500">대기 중…</p>
                  )}
                </div>
              </div>

              {/* 현재 진행 / 대기 태스크 */}
              <div className="border-t border-slate-700/60 pt-4">
                <p className="text-xs text-slate-500 mb-2">활성 태스크</p>
                {inProgressTask ? (
                  <div className="inline-flex items-center gap-2 text-sm text-sky-400 font-medium">
                    <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                    {TASK_TYPE_LABEL[inProgressTask.task_type] ?? inProgressTask.task_type}
                    <span className="text-xs text-slate-500 tabular-nums">
                      #{inProgressTask.task_id}
                      {inProgressTask.record_id != null && ` · 기록 #${inProgressTask.record_id}`}
                    </span>
                  </div>
                ) : pendingTasks.length > 0 ? (
                  <p className="text-sm text-slate-400">대기 중</p>
                ) : (
                  <p className="text-sm text-slate-500">유휴 (큐 비어있음)</p>
                )}
                {pendingTasks.length > 0 && (
                  <p className="text-xs text-slate-500 mt-1.5">
                    대기 {pendingTasks.length}건
                  </p>
                )}
              </div>
            </div>

            {/* 미니맵 — RobotLocationMiniMap 자체 카드 스타일 보유 */}
            {liveLocation ? (
              <RobotLocationMiniMap
                robotId={robotId}
                pos_x={liveLocation.pos_x}
                pos_y={liveLocation.pos_y}
                heading={liveLocation.heading}
                status={currentStatus}
              />
            ) : (
              <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 flex items-center justify-center text-sm text-slate-500 min-h-[200px]">
                위치 신호 대기 중…
              </div>
            )}
          </div>

          {/* 2행: 제어 + 페어 + 미해결 긴급 (3-col) */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <RobotControls
              robotId={robotId}
              currentStatus={currentStatus}
              currentTaskId={liveStatus?.task_id}
            />
            {robot.pair_robot_id != null ? (
              <PartnerCard
                pairRobotId={robot.pair_robot_id}
                pairRobotCode={robot.pair_robot_code}
              />
            ) : (
              <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 flex items-center justify-center text-sm text-slate-500">
                페어 파트너 없음
              </div>
            )}
            <RobotEmergencyLogs robotId={robotId} unresolvedOnly />
          </div>

          {/* 3행: 상태 이력 (full width) */}
          <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
            <h3 className="text-base font-semibold text-white mb-4">상태 이력</h3>
            <RobotStatusTimeline robotId={robotId} />
          </div>
        </>
      ) : null}
    </div>
  );
}

/**
 * 페어 파트너 로봇 카드.
 */
function PartnerCard({
  pairRobotId,
  pairRobotCode,
}: {
  pairRobotId: number;
  pairRobotCode: string | null;
}) {
  const liveStatus = useRobotStatus(pairRobotId);
  const liveLocation = useRobotLocation(pairRobotId);
  const heartbeat = useRobotHeartbeat(pairRobotId);
  const statusInfo = liveStatus?.status ? ROBOT_STATUS_META[liveStatus.status] : null;
  const mock = getRobotMock(pairRobotId);

  return (
    <Link
      to={`/admin/robots/${pairRobotId}`}
      className="block bg-slate-800 border border-slate-700 hover:border-sky-500/40 rounded-xl p-5 transition-colors"
    >
      <div className="flex items-baseline justify-between mb-3">
        <span className="text-xs text-slate-500">페어 파트너</span>
        <span className="text-xs text-sky-400">→ 상세</span>
      </div>
      <p className="text-lg font-bold text-white mb-3">
        {pairRobotCode ?? `로봇 #${pairRobotId}`}
      </p>

      <div className="space-y-1.5 text-xs">
        <div className="flex items-baseline justify-between">
          <span className="text-slate-500">상태</span>
          {statusInfo ? (
            <span className={`font-semibold ${statusInfo.text}`}>{statusInfo.label}</span>
          ) : (
            <span className="text-slate-500">—</span>
          )}
        </div>
        {mock && (
          <div className="flex items-baseline justify-between">
            <span className="text-slate-500">배터리</span>
            <span
              className={`font-semibold tabular-nums ${BATTERY_TEXT_CLASS[batteryTone(mock.battery)]}`}
            >
              {mock.battery}%
            </span>
          </div>
        )}
        <div className="flex items-baseline justify-between">
          <span className="text-slate-500">통신</span>
          <span
            className={
              heartbeat.isOnline
                ? 'text-emerald-400'
                : heartbeat.lastSeenAt
                  ? 'text-rose-400'
                  : 'text-slate-500'
            }
          >
            {heartbeat.isOnline ? '연결' : heartbeat.lastSeenAt ? 'offline' : '신호 없음'}
          </span>
        </div>
        <div className="flex items-baseline justify-between">
          <span className="text-slate-500">위치</span>
          {liveLocation ? (
            <span className="text-slate-300 tabular-nums">
              ({liveLocation.pos_x.toFixed(2)}, {liveLocation.pos_y.toFixed(2)})
            </span>
          ) : (
            <span className="text-slate-500">대기</span>
          )}
        </div>
      </div>
    </Link>
  );
}
