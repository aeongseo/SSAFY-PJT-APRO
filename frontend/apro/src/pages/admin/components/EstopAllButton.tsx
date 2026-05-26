// 전체 E-stop / Resume 빠른 액션 버튼.
//
// 어드민 헤더 우측 배치. 클릭 → 확인 → 모든 로봇에게 POST /robots/{id}/estop
// (또는 /resume) **순차** 호출. 각 호출 사이 짧은 지연(150ms) 으로 BE 부하 완화.
//
// 이전 버전은 Promise.allSettled 로 동시 호출 → BE 가 동시 트랜잭션/MQTT publish 처리하다
// 일시 응답 불가 상태가 되어 헬스/슬롯/로봇 등 다른 GET 요청까지 줄줄이 죽는 현상이 있었다.
// 직렬화 + 짧은 throttle 로 안정성 확보.
//
// 진행 상황은 toast(loading → success/error) 로 노출. 부분 실패도 명시.
import { AlertOctagon, Play } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

import { postRobotEstop, postRobotResume } from '@/api/robot';

import { useMapContext } from '../MapContext';

const STEP_DELAY_MS = 150; // 호출 간 throttle

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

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

    // 로딩 toast — 진행 표시.
    const toastId = toast.loading(`${action === 'estop' ? '정지' : '재개'} 진행 중… 0/${robots.length}`);

    let ok = 0;
    let fail = 0;
    const failedCodes: string[] = [];

    // 순차 호출 + 호출 간 짧은 지연.
    for (let i = 0; i < robots.length; i++) {
      const r = robots[i];
      try {
        if (action === 'estop') {
          await postRobotEstop(r.robot_id, { reason: 'manual_stop' });
        } else {
          await postRobotResume(r.robot_id);
        }
        ok += 1;
      } catch {
        fail += 1;
        failedCodes.push(r.robot_code);
      }
      // toast 진행 상황 업데이트.
      toast.loading(
        `${action === 'estop' ? '정지' : '재개'} 진행 중… ${i + 1}/${robots.length}`,
        { id: toastId },
      );
      // 마지막 호출 뒤엔 sleep 생략.
      if (i < robots.length - 1) await sleep(STEP_DELAY_MS);
    }

    setBusy(null);

    if (fail === 0) {
      toast.success(`${successMsg} (로봇 ${ok}대)`, { id: toastId });
    } else {
      toast.error(
        `일부 실패 — 성공 ${ok} / 실패 ${fail}${failedCodes.length > 0 ? ` (${failedCodes.join(', ')})` : ''}`,
        { id: toastId },
      );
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
        title="모든 로봇 비상 정지 (순차)"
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
        title="모든 로봇 운행 재개 (순차)"
      >
        <Play className="w-3.5 h-3.5" aria-hidden="true" />
        {busy === 'resume' ? '재개 중…' : '재개'}
      </button>
    </div>
  );
}
