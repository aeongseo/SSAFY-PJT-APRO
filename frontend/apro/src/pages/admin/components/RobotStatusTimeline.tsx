// 로봇 상태 이력 타임라인.
//
// 예영 BE (GET /robots/{id}/history — 티켓 165) 미구현 시 placeholder.
// 구현 후 시간 역순으로 상태 변화를 표시한다.
import { useRobotHistory } from '@/api/robot';
import { ROBOT_STATUS_META } from '@/constants/robotStatus';

interface Props {
  robotId: number;
  limit?: number;
}

export default function RobotStatusTimeline({ robotId, limit = 50 }: Props) {
  const { data, isLoading, error } = useRobotHistory(robotId, { limit });

  if (error) {
    return (
      <div className="bg-slate-800 border border-slate-700 rounded-xl p-6 text-center">
        <p className="text-slate-400 mb-1">BE 준비 중</p>
        <p className="text-xs text-slate-600">
          GET /robots/{robotId}/history 엔드포인트가 아직 구현되지 않았습니다.
        </p>
      </div>
    );
  }

  if (isLoading) {
    return <p className="text-sm text-slate-500">불러오는 중…</p>;
  }

  if (!data || data.items.length === 0) {
    return <p className="text-sm text-slate-500">상태 이력이 없습니다.</p>;
  }

  // 최신이 위로 오도록 역순 정렬 (BE 가 시간순일 수도 있으니 보정)
  const items = [...data.items].sort((a, b) =>
    new Date(b.time).getTime() - new Date(a.time).getTime(),
  );

  return (
    <ol className="relative border-l border-slate-700 ml-2">
      {items.map((it, idx) => {
        const s = ROBOT_STATUS_META[it.status];
        return (
          <li key={`${it.time}-${idx}`} className="mb-4 ml-4">
            <span
              className={`absolute -left-1.5 w-3 h-3 rounded-full border-2 border-slate-800 ${s.dot}`}
            />
            <div className="flex items-baseline gap-2">
              <span className="text-sm font-semibold text-white">{s.label}</span>
              {it.task_id != null && (
                <span className="text-xs text-slate-500 tabular-nums">
                  task #{it.task_id}
                </span>
              )}
            </div>
            <time className="text-xs text-slate-500">
              {new Date(it.time).toLocaleString('ko-KR')}
            </time>
          </li>
        );
      })}
    </ol>
  );
}
