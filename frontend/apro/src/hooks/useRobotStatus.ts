import { useState } from 'react';

import { recordHeartbeat } from '@/hooks/heartbeatStore';
import { useWebSocket } from '@/hooks/useWebSocket';
import type { WsRobotStatusMessage } from '@/types/api';

export function useRobotStatus(robotId: number | null | undefined) {
  const [status, setStatus] = useState<WsRobotStatusMessage | null>(null);

  useWebSocket<WsRobotStatusMessage>(
    robotId != null ? `/ws/robots/${robotId}/status` : null,
    {
      enabled: robotId != null,
      onMessage: (msg) => {
        setStatus(msg);
        if (robotId != null) recordHeartbeat(robotId);
      },
    },
  );

  return status;
}
