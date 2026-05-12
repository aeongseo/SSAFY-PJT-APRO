// 로봇 상태 이력 타임라인.
//
// 예영 BE (GET /robots/{id}/history — 티켓 165) 미구현 시 placeholder.
// 구현 후 시간 역순으로 상태 변화를 표시한다.
import { useRobotHistory } from '@/api/robot';
import type { RobotStatus } from '@/types/api';

const STATUS_LABEL: Record<RobotStatus, { label: string; dot: string }> = {
  idle: { label: '대기', dot: 'bg-zinc-400' },
  moving: { label: '이동중', dot: 'bg-sky-400' },
  moving_done: { label: '이동완료', dot: 'bg-sky-300' },
  lifting: { label: '리프트중', dot: 'bg-amber-400' },
  lifting_done: { label: '리프트완료', dot: 'bg-amber-300' },
  lowering: { label: '하강중', dot: 'bg-amber-400' },
  lowering_done: { label: '하강완료', dot: 'bg-amber-300' },
  estop: { label: '비상정지', dot: 'bg-rose-500' },
  offline: { label: '오프라인', dot: 'bg-zinc-600' },
};

interface Props {
  robotId: number;
  limit?: number;
}

export default function RobotStatusTimeline({ robotId, limit = 50 }: Props) {
  const { data, isLoading, error } = useRobotHistory(robotId, { limit });

  if (error) {
    return (
      <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 text-center">
        <p className="text-zinc-400 mb-1">BE 준비 중</p>
        <p className="text-xs text-zinc-600">
          GET /robots/{robotId}/history 엔드포인트가 아직 구현되지 않았습니다.
        </p>
      </div>
    );
  }

  if (isLoading) {
    return <p className="text-sm text-zinc-500">불러오는 중…</p>;
  }

  if (!data || data.items.length === 0) {
    return <p className="text-sm text-zinc-500">상태 이력이 없습니다.</p>;
  }

  // 최신이 위로 오도록 역순 정렬 (BE 가 시간순일 수도 있으니 보정)
  const items = [...data.items].sort((a, b) =>
    new Date(b.time).getTime() - new Date(a.time).getTime(),
  );

  return (
    <ol className="relative border-l border-zinc-800 ml-2">
      {items.map((it, idx) => {
        const s = STATUS_LABEL[it.status];
        return (
          <li key={`${it.time}-${idx}`} className="mb-4 ml-4">
            <span
              className={`absolute -left-1.5 w-3 h-3 rounded-full border-2 border-zinc-900 ${s.dot}`}
            />
            <div className="flex items-baseline gap-2">
              <span className="text-sm font-semibold text-white">{s.label}</span>
              {it.task_id != null && (
                <span className="text-xs text-zinc-500 tabular-nums">
                  task #{it.task_id}
                </span>
              )}
            </div>
            <time className="text-xs text-zinc-500">
              {new Date(it.time).toLocaleString('ko-KR')}
            </time>
          </li>
        );
      })}
    </ol>
  );
}
