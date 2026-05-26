import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';

import { getRobot } from '@/api/robot';
import { recordHeartbeat } from '@/hooks/heartbeatStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import type { WsRobotStatusMessage } from '@/types/api';

// WS 가 도착하기 전까지의 빈 구간을 HTTP seed 로 메운다.
// WS 는 상태 변화 시점에만 push 되므로 이미 in_progress 인 로봇에 늦게 구독하면
// task_id 를 영영 알 수 없어 경로 오버레이가 그려지지 않는 문제(슬롯 페이지 이동 후
// 복귀 시 경로 미표시 등) 가 있었다. /robots/{id} 의 current_task.task_id 로 초기 채움.
export function useRobotStatus(robotId: number | null | undefined) {
  const [wsStatus, setWsStatus] = useState<WsRobotStatusMessage | null>(null);

  const seedQuery = useQuery({
    queryKey: ['robot-status-seed', robotId],
    queryFn: () => getRobot(robotId as number),
    enabled: robotId != null,
    // 한 번 받으면 WS 가 라이브로 덮어쓴다. 굳이 자주 폴링할 필요 없음.
    staleTime: Infinity,
  });

  useWebSocket<WsRobotStatusMessage>(
    robotId != null ? `/ws/robots/${robotId}/status` : null,
    {
      enabled: robotId != null,
      onMessage: (msg) => {
        setWsStatus(msg);
        if (robotId != null) recordHeartbeat(robotId);
      },
    },
  );

  // WS 메시지가 한 번이라도 도착하면 그게 진실. 그 전까진 HTTP seed.
  return useMemo<WsRobotStatusMessage | null>(() => {
    if (wsStatus) return wsStatus;
    if (seedQuery.data) {
      const ct = seedQuery.data.current_task as { task_id?: number } | null;
      return {
        robot_id: seedQuery.data.robot_id,
        status: seedQuery.data.status,
        task_id: ct?.task_id ?? null,
      };
    }
    return null;
  }, [wsStatus, seedQuery.data]);
}
