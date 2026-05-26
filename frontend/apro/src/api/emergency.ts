// 긴급 로그 API. 예영 BE 명세 기반.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type {
  EmergencyLogListResponse,
  EmergencyResolveResponse,
} from '@/types/api';

export interface EmergencyLogsParams {
  robot_id?: number | null;
  // null = 미지정 (BE 에 쿼리 파라미터를 보내지 않음). boolean 은 명시 필터.
  resolved?: boolean | null;
  from?: string | null;
  to?: string | null;
}

export async function getEmergencyLogs(
  params?: EmergencyLogsParams,
): Promise<EmergencyLogListResponse> {
  // null·undefined 값은 BE 에 보내지 않는다. axios 가 null 을 그대로 직렬화해
  // ?resolved=null 같은 쿼리스트링이 생기면 BE pydantic 이 bool 파싱에 실패한다.
  const cleaned: Record<string, unknown> = {};
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== null && v !== undefined) cleaned[k] = v;
    }
  }
  const { data } = await api.get<EmergencyLogListResponse>('/emergency-logs', {
    params: cleaned,
  });
  return data;
}

export function useEmergencyLogs(params?: EmergencyLogsParams) {
  return useQuery({
    queryKey: ['emergency-logs', params],
    queryFn: () => getEmergencyLogs(params),
    retry: 1,
  });
}

// ── 복구 표시 (INFRA-294) ─────────────────────────────────────────────────

export async function resolveEmergencyLog(
  logId: number,
): Promise<EmergencyResolveResponse> {
  const { data } = await api.patch<EmergencyResolveResponse>(
    `/emergency-logs/${logId}/resolved`,
  );
  return data;
}

export function useResolveEmergencyLog() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (logId: number) => resolveEmergencyLog(logId),
    onSuccess: () => {
      // 모든 emergency-logs 쿼리 무효화 (필터 조합 무관).
      queryClient.invalidateQueries({ queryKey: ['emergency-logs'] });
    },
  });
}
