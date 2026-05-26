// 로봇 위치 실시간 구독 훅.
//
// 연결 직후 서버가 초기 push 1건을 보내고, 이후 위치 변경 시마다 push.
import { useState } from 'react';

import { recordHeartbeat } from '@/hooks/heartbeatStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import type { WsLocationMessage } from '@/types/api';

export function useRobotLocation(robotId: number | null | undefined) {
  const [location, setLocation] = useState<WsLocationMessage | null>(null);

  useWebSocket<WsLocationMessage>(
    robotId != null ? `/ws/robots/${robotId}/location` : null,
    {
      enabled: robotId != null,
      onMessage: (msg) => {
        setLocation(msg);
        if (robotId != null) recordHeartbeat(robotId);
      },
    },
  );

  return location;
}
