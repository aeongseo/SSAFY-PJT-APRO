// 긴급 로그 API. 예영 BE 명세 기반.
import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { EmergencyLogListResponse } from '@/types/api';

export async function getEmergencyLogs(params?: {
  robot_id?: number;
  resolved?: boolean;
  from?: string;
  to?: string;
}): Promise<EmergencyLogListResponse> {
  const { data } = await api.get<EmergencyLogListResponse>('/emergency-logs', { params });
  return data;
}

export function useEmergencyLogs(params?: Parameters<typeof getEmergencyLogs>[0]) {
  return useQuery({
    queryKey: ['emergency-logs', params],
    queryFn: () => getEmergencyLogs(params),
    retry: 1,
  });
}
