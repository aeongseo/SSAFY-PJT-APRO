// 어드민 로봇 목록 페이지.
//
// 예영 BE (GET /robots) 명세 기반 Contract-first. 행 클릭 시 상세 페이지로 이동.
import { Truck } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

import { useRobots } from '@/api/robot';
import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { RobotListItem } from '@/types/api';

export default function RobotsPage() {
  const robotsQuery = useRobots();
  const navigate = useNavigate();

  return (
    <div className="space-y-6">
      <header className="flex items-baseline justify-between">
        <h2 className="text-2xl font-bold text-white">로봇</h2>
        {robotsQuery.data && (
          <span className="text-sm text-slate-400">총 {robotsQuery.data.items.length}대</span>
        )}
      </header>

      {robotsQuery.error ? (
        <div className="bg-slate-800 border border-slate-700 rounded-xl p-10 text-center">
          <p className="text-slate-400 mb-1">BE 준비 중</p>
          <p className="text-xs text-slate-600">
            GET /robots 엔드포인트가 아직 구현되지 않았습니다.
          </p>
        </div>
      ) : robotsQuery.isLoading ? (
        <p className="text-sm text-slate-500">불러오는 중…</p>
      ) : !robotsQuery.data || robotsQuery.data.items.length === 0 ? (
        <p className="text-sm text-slate-500">등록된 로봇이 없습니다.</p>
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
  const status = ROBOT_STATUS_META[currentStatus];
  const carrying = usePairCarrying(currentStatus);

  return (
    <button
      onClick={onClick}
      className="text-left bg-slate-800 border border-slate-700 hover:border-sky-500/40 hover:bg-slate-700/50 rounded-xl p-5 transition-colors"
    >
      <div className="flex items-baseline justify-between mb-3">
        <span className="text-lg font-bold text-white">{robot.robot_code}</span>
        <span className="text-xs text-slate-500 tabular-nums">#{robot.robot_id}</span>
      </div>
      <div className="flex items-center justify-between">
        <span className={`text-sm font-semibold ${status.text}`}>{status.label}</span>
        {carrying && (
          <span className="inline-flex items-center gap-1 text-xs text-amber-300 bg-amber-400/10 px-2 py-0.5 rounded-full">
            <Truck className="w-3 h-3" aria-hidden="true" />
            운반중
          </span>
        )}
      </div>
    </button>
  );
}
