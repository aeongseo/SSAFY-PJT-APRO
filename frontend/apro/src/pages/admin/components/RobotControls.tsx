// 로봇 상세 페이지의 E-stop / Resume / Task Cancel 컨트롤.
//
// 현재 status 가 estop 이면 Resume 버튼, 그 외엔 E-stop 버튼을 표시한다.
// 진행 중인 태스크가 있으면 별도 "현재 태스크 취소" 버튼도 노출 (INFRA-294).
// 클릭 시 confirm 으로 의도 확인 → API 호출 → WS 로 자동 status 갱신.
import { useState } from 'react';

import { useRobotEstop, useRobotResume } from '@/api/robot';
import { useCancelTask } from '@/api/task';
import Button from '@/components/ui/Button';
import { extractErrorMessage } from '@/lib/api';
import type { RobotStatus } from '@/types/api';

interface Props {
  robotId: number;
  /** 현재 상태 (실시간 우선). estop 여부에 따라 버튼이 바뀐다. */
  currentStatus: RobotStatus | null | undefined;
  /** 현재 진행 중인 태스크 id (실시간). null 이면 취소 버튼 미노출. */
  currentTaskId?: number | null;
}

export default function RobotControls({ robotId, currentStatus, currentTaskId }: Props) {
  const estopMutation = useRobotEstop(robotId);
  const resumeMutation = useRobotResume(robotId);
  const cancelTaskMutation = useCancelTask();
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const isEstopped = currentStatus === 'estop';

  const handleEstop = () => {
    if (!window.confirm('로봇을 긴급 정지시킵니다. 진행할까요?')) return;
    setErrorMessage(null);
    estopMutation.mutate(undefined, {
      onError: (err) => setErrorMessage(extractErrorMessage(err)),
    });
  };

  const handleResume = () => {
    if (!window.confirm('긴급 정지를 해제합니다. 진행할까요?')) return;
    setErrorMessage(null);
    resumeMutation.mutate(undefined, {
      onError: (err) => setErrorMessage(extractErrorMessage(err)),
    });
  };

  const handleCancelTask = () => {
    if (currentTaskId == null) return;
    if (!window.confirm(`현재 태스크(#${currentTaskId})를 취소합니다. 진행할까요?`)) return;
    setErrorMessage(null);
    cancelTaskMutation.mutate(currentTaskId, {
      onError: (err) => setErrorMessage(extractErrorMessage(err)),
    });
  };

  return (
    <div className="bg-slate-800 border border-slate-700 rounded-xl p-5 space-y-3">
      <p className="text-xs text-slate-500">긴급 제어</p>

      {isEstopped ? (
        <Button
          variant="primary"
          size="lg"
          onClick={handleResume}
          disabled={resumeMutation.isPending}
          className="w-full"
        >
          {resumeMutation.isPending ? '해제 중…' : '정지 해제 (Resume)'}
        </Button>
      ) : (
        <Button
          variant="danger"
          size="lg"
          onClick={handleEstop}
          disabled={estopMutation.isPending}
          className="w-full"
        >
          {estopMutation.isPending ? '정지 중…' : '긴급 정지 (E-stop)'}
        </Button>
      )}

      {/* 현재 진행 중인 태스크 취소 — task_id 있을 때만 노출 */}
      {currentTaskId != null && (
        <Button
          variant="secondary"
          size="md"
          onClick={handleCancelTask}
          disabled={cancelTaskMutation.isPending}
          className="w-full"
        >
          {cancelTaskMutation.isPending
            ? '취소 중…'
            : `현재 태스크 취소 (#${currentTaskId})`}
        </Button>
      )}

      {errorMessage && (
        <p className="text-xs text-rose-400">{errorMessage}</p>
      )}

      <p className="text-xs text-slate-600 leading-relaxed">
        {isEstopped
          ? 'Resume 호출 시 로봇이 idle 로 복귀하며 다음 태스크를 받을 준비를 한다.'
          : 'E-stop 즉시 모든 모터가 정지되고 emergency_log 가 기록된다.'}
      </p>
    </div>
  );
}
