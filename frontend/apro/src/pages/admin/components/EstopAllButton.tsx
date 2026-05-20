// 전체 E-stop / Resume 빠른 액션 버튼.
//
// 어드민 헤더 우측에 배치. 클릭 → 확인 다이얼로그 → 모든 로봇에게 POST /robots/{id}/estop
// (또는 /resume) 순차 호출. 결과는 toast 로 통보.
//
// 새 BE 엔드포인트 없이 기존 단일 로봇 API 를 반복 호출 — 따라서 부분 실패 가능.
// 결과 집계 후 사용자에게 명시 (성공 N, 실패 M).
import { AlertOctagon, Play } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

import { postRobotEstop, postRobotResume } from '@/api/robot';

import { useMapContext } from '../MapContext';

export default function EstopAllButton() {
  const { robotsQuery } = useMapContext();
  const robots = robotsQuery.data?.items ?? [];
  const [busy, setBusy] = useState<'estop' | 'resume' | null>(null);

  const runForAll = async (
    action: 'estop' | 'resume',
    confirmMsg: string,
    successMsg: string,
  ) => {
    if (robots.length === 0) {
      toast.error('대상 로봇이 없습니다.');
      return;
    }
    if (!window.confirm(confirmMsg)) return;

    setBusy(action);
    const results = await Promise.allSettled(
      robots.map((r) =>
        action === 'estop'
          ? postRobotEstop(r.robot_id, { reason: 'manual_stop' })
          : postRobotResume(r.robot_id),
      ),
    );
    const ok = results.filter((r) => r.status === 'fulfilled').length;
    const fail = results.length - ok;
    setBusy(null);

    if (fail === 0) {
      toast.success(`${successMsg} (로봇 ${ok}대)`);
    } else {
      toast.error(`일부 실패 — 성공 ${ok} / 실패 ${fail}`);
    }
  };

  return (
    <div className="inline-flex items-center gap-1">
      <button
        type="button"
        onClick={() =>
          runForAll(
            'estop',
            `전체 로봇(${robots.length}대) 비상 정지합니다. 진행할까요?`,
            '전체 정지 완료',
          )
        }
        disabled={busy != null || robots.length === 0}
        className="inline-flex items-center gap-1.5 text-xs font-bold text-rose-100 bg-rose-600 hover:bg-rose-500 disabled:opacity-50 disabled:cursor-not-allowed rounded-md px-2.5 py-1 transition-colors"
        title="모든 로봇 비상 정지"
      >
        <AlertOctagon className="w-3.5 h-3.5" aria-hidden="true" />
        {busy === 'estop' ? '정지 중…' : '전체 정지'}
      </button>
      <button
        type="button"
        onClick={() =>
          runForAll(
            'resume',
            `전체 로봇(${robots.length}대) 운행 재개합니다. 진행할까요?`,
            '전체 재개 완료',
          )
        }
        disabled={busy != null || robots.length === 0}
        className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-300 hover:text-emerald-200 hover:bg-emerald-500/10 disabled:opacity-50 disabled:cursor-not-allowed rounded-md px-2 py-1 transition-colors"
        title="모든 로봇 운행 재개"
      >
        <Play className="w-3.5 h-3.5" aria-hidden="true" />
        {busy === 'resume' ? '재개 중…' : '재개'}
      </button>
    </div>
  );
}
