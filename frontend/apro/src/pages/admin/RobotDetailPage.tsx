// 로봇 상세 페이지 — /admin/robots/:id
//
// 기본 정보 + 실시간 위치/상태 + 상태 이력 타임라인.
// Contract-first: BE 미구현 영역은 각 컴포넌트가 폴백/placeholder 처리.
import { Truck } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';

import { useRobot } from '@/api/robot';
import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';

import RobotControls from './components/RobotControls';
import RobotEmergencyLogs from './components/RobotEmergencyLogs';
import RobotLocationMiniMap from './components/RobotLocationMiniMap';
import RobotStatusTimeline from './components/RobotStatusTimeline';

export default function RobotDetailPage() {
  const { robotId: robotIdParam } = useParams();
  const robotId = robotIdParam ? Number(robotIdParam) : null;

  const robotQuery = useRobot(robotId);
  const liveLocation = useRobotLocation(robotId);
  const liveStatus = useRobotStatus(robotId);

  const robot = robotQuery.data;
  // 실시간 상태 우선, 없으면 fetch 결과로 fallback.
  const currentStatus = liveStatus?.status ?? robot?.status;
  // 모든 hook 호출은 early return 보다 위에 와야 한다 (react-hooks/rules-of-hooks).
  const carrying = usePairCarrying(currentStatus);

  if (robotId == null || Number.isNaN(robotId)) {
    return <p className="text-slate-400">잘못된 로봇 ID 입니다.</p>;
  }

  const statusInfo = currentStatus ? ROBOT_STATUS_META[currentStatus] : null;

  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <Link
          to="/admin/robots"
          className="text-sm text-slate-400 hover:text-white inline-flex items-center gap-1"
        >
          ← 로봇 목록
        </Link>
        <h2 className="text-2xl font-bold text-white">
          {robot?.robot_code ?? `로봇 #${robotId}`}
        </h2>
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
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-4">
          {/* 좌측: 기본 정보 + 타임라인 */}
          <div className="space-y-4">
            <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 space-y-3">
              <div className="flex items-baseline gap-3">
                <span className="text-xs text-slate-500">상태</span>
                {statusInfo ? (
                  <span className={`text-base font-semibold ${statusInfo.text}`}>
                    {statusInfo.label}
                  </span>
                ) : (
                  <span className="text-base text-slate-500">—</span>
                )}
                {liveStatus?.task_id != null && (
                  <span className="text-xs text-slate-500 tabular-nums">
                    task #{liveStatus.task_id}
                  </span>
                )}
                {carrying && (
                  <span className="ml-auto inline-flex items-center gap-1 text-xs text-amber-300 bg-amber-400/10 px-2 py-0.5 rounded-full">
                    <Truck className="w-3 h-3" aria-hidden="true" />
                    차량 운반중
                  </span>
                )}
              </div>

              <div className="flex items-baseline gap-3">
                <span className="text-xs text-slate-500">실시간 위치</span>
                {liveLocation ? (
                  <span className="text-sm text-slate-200 tabular-nums">
                    ({liveLocation.pos_x.toFixed(2)}, {liveLocation.pos_y.toFixed(2)}){' '}
                    <span className="text-slate-500 ml-2">
                      heading {(liveLocation.heading).toFixed(2)} rad
                    </span>
                  </span>
                ) : (
                  <span className="text-sm text-slate-500">데이터 대기 중…</span>
                )}
              </div>
            </div>

            <RobotControls
              robotId={robotId}
              currentStatus={currentStatus}
              currentTaskId={liveStatus?.task_id}
            />

            <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
              <h3 className="text-base font-semibold text-white mb-4">상태 이력</h3>
              <RobotStatusTimeline robotId={robotId} />
            </div>
          </div>

          {/* 우측: 현재 위치 미니맵 + 페어 파트너 + 미해결 긴급 + 현재 태스크 + 마지막 알려진 위치(서버) */}
          <aside className="space-y-4">
            {liveLocation && (
              <RobotLocationMiniMap
                robotId={robotId}
                pos_x={liveLocation.pos_x}
                pos_y={liveLocation.pos_y}
                heading={liveLocation.heading}
                status={currentStatus}
              />
            )}

            {robot.pair_robot_id != null && (
              <PartnerCard
                pairRobotId={robot.pair_robot_id}
                pairRobotCode={robot.pair_robot_code}
              />
            )}

            <RobotEmergencyLogs robotId={robotId} unresolvedOnly />

            {robot.current_task && Object.keys(robot.current_task).length > 0 && (
              <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
                <p className="text-xs text-slate-500 mb-2">현재 태스크</p>
                <pre className="text-xs text-slate-300 overflow-auto">
                  {JSON.stringify(robot.current_task, null, 2)}
                </pre>
              </div>
            )}

            {robot.last_location && (
              <div className="bg-slate-800 border border-slate-700 rounded-xl p-5">
                <p className="text-xs text-slate-500 mb-2">서버 기록 위치</p>
                <p className="text-sm text-slate-300 tabular-nums">
                  ({robot.last_location.pos_x.toFixed(2)},{' '}
                  {robot.last_location.pos_y.toFixed(2)})
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  {new Date(robot.last_location.time).toLocaleString('ko-KR')}
                </p>
              </div>
            )}
          </aside>
        </div>
      ) : null}
    </div>
  );
}

/**
 * 페어 파트너 로봇 카드.
 * 클릭 로봇과 같은 페어의 다른 로봇을 실시간 위치/상태와 함께 보여주고
 * 클릭 시 그 로봇의 상세 페이지로 이동한다.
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
  const statusInfo = liveStatus?.status ? ROBOT_STATUS_META[liveStatus.status] : null;

  return (
    <Link
      to={`/admin/robots/${pairRobotId}`}
      className="block bg-slate-800 border border-slate-700 hover:border-sky-500/40 rounded-xl p-5 transition-colors"
    >
      <p className="text-xs text-slate-500 mb-2">페어 파트너</p>
      <p className="text-lg font-bold text-white mb-3">
        {pairRobotCode ?? `로봇 #${pairRobotId}`}
      </p>

      <div className="space-y-1 text-xs">
        <div className="flex items-baseline gap-2">
          <span className="text-slate-500 w-12 shrink-0">상태</span>
          {statusInfo ? (
            <span className={`font-semibold ${statusInfo.text}`}>{statusInfo.label}</span>
          ) : (
            <span className="text-slate-500">—</span>
          )}
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-slate-500 w-12 shrink-0">위치</span>
          {liveLocation ? (
            <span className="text-slate-300 tabular-nums">
              ({liveLocation.pos_x.toFixed(2)}, {liveLocation.pos_y.toFixed(2)})
            </span>
          ) : (
            <span className="text-slate-500">데이터 대기 중…</span>
          )}
        </div>
      </div>

      <p className="text-xs text-sky-400 mt-3">→ 상세 보기</p>
    </Link>
  );
}
