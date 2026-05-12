// 어드민 로봇 목록 페이지.
//
// 예영 BE (GET /robots) 명세 기반 Contract-first. 행 클릭 시 상세 페이지로 이동.
import { useNavigate } from 'react-router-dom';

import { useRobots } from '@/api/robot';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { RobotListItem, RobotStatus } from '@/types/api';

const STATUS_LABEL: Record<RobotStatus, { label: string; color: string }> = {
  idle: { label: '대기', color: 'text-zinc-300' },
  moving: { label: '이동중', color: 'text-sky-400' },
  moving_done: { label: '이동완료', color: 'text-sky-300' },
  lifting: { label: '리프트중', color: 'text-amber-400' },
  lifting_done: { label: '리프트완료', color: 'text-amber-300' },
  lowering: { label: '하강중', color: 'text-amber-400' },
  lowering_done: { label: '하강완료', color: 'text-amber-300' },
  estop: { label: '비상정지', color: 'text-rose-400' },
  offline: { label: '오프라인', color: 'text-zinc-500' },
};

export default function RobotsPage() {
  const robotsQuery = useRobots();
  const navigate = useNavigate();

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">로봇</h2>
        {robotsQuery.data && (
          <span className="text-sm text-zinc-400">총 {robotsQuery.data.items.length}대</span>
        )}
      </header>

      {robotsQuery.error ? (
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-10 text-center">
          <p className="text-zinc-400 mb-1">BE 준비 중</p>
          <p className="text-xs text-zinc-600">
            GET /robots 엔드포인트가 아직 구현되지 않았습니다.
          </p>
        </div>
      ) : robotsQuery.isLoading ? (
        <p className="text-sm text-zinc-500">불러오는 중…</p>
      ) : !robotsQuery.data || robotsQuery.data.items.length === 0 ? (
        <p className="text-sm text-zinc-500">등록된 로봇이 없습니다.</p>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {robotsQuery.data.items.map((r) => (
            <RobotCard
              key={r.robot_id}
              robot={r}
              onClick={() => navigate(`/admin/robots/${r.robot_id}`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function RobotCard({ robot, onClick }: { robot: RobotListItem; onClick: () => void }) {
  const liveStatus = useRobotStatus(robot.robot_id);
  const currentStatus = liveStatus?.status ?? robot.status;
  const status = STATUS_LABEL[currentStatus];
  const carrying = usePairCarrying(currentStatus);

  return (
    <button
      onClick={onClick}
      className="text-left bg-zinc-900 border border-zinc-800 hover:border-sky-500/40 hover:bg-zinc-800/50 rounded-xl p-5 transition-colors"
    >
      <div className="flex items-baseline justify-between mb-3">
        <span className="text-lg font-bold text-white">{robot.robot_code}</span>
        <span className="text-xs text-zinc-500 tabular-nums">#{robot.robot_id}</span>
      </div>
      <div className="flex items-center justify-between">
        <span className={`text-sm font-semibold ${status.color}`}>{status.label}</span>
        {carrying && (
          <span className="text-xs text-amber-300 bg-amber-400/10 px-2 py-0.5 rounded-full">
            🚗 운반중
          </span>
        )}
      </div>
    </button>
  );
}
