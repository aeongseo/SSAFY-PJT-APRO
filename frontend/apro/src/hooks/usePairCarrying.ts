// 페어가 차량을 운반 중인지 판정하는 state machine 훅.
//
// 정의: "lifting" 상태 진입 시점부터 "lowering_done" 진입 시점까지 = 차량 운반 중
// 그 사이의 moving / moving_done / lifting_done / lowering 도 운반 중으로 간주한다.
//
// 한 페어의 두 로봇은 동기화되어 같은 상태로 진행한다고 가정한다.
// (BE dispatcher 가 leader 에게 task 를 주면 follower 가 미러링하는 구조)
// 따라서 leader 의 status 하나로 판정한다.
//
// 페이지 새로 고침 시 history 가 없으므로 초기값은 현재 status 가
// {lifting, lifting_done, lowering, lowering_done} 중 하나면 true 로 시작.
// 이 4개에 해당하지 않으면 false (moving 중일 가능성 있지만 정확한 추정 불가).
import { useEffect, useState } from 'react';

import type { RobotStatus } from '@/types/api';

/** 명백히 운반 중으로 판정되는 status (state machine 초기값 추정용). */
const CARRYING_STATUSES = new Set<RobotStatus>([
  'lifting',
  'lifting_done',
  'lowering',
  'lowering_done',
]);

export function usePairCarrying(status: RobotStatus | null | undefined): boolean {
  const [carrying, setCarrying] = useState<boolean>(() => {
    return status != null && CARRYING_STATUSES.has(status);
  });

  useEffect(() => {
    if (!status) return;
    if (status === 'lifting') {
      // 차량 들어올리기 시작 — 운반 시작
      setCarrying(true);
    } else if (status === 'lowering_done') {
      // 차량 내려놓기 완료 — 운반 종료
      setCarrying(false);
    } else if (status === 'idle' || status === 'estop' || status === 'offline') {
      // 명백히 운반 종료 상태
      setCarrying(false);
    }
    // moving / moving_done / lifting_done / lowering 은 carrying 상태를 유지한다.
  }, [status]);

  return carrying;
}
