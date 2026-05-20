// 시스템 헬스 API.
//
// INFRA-293 가 /api/v1/health 엔드포인트로 BE / DB / Redis / MQTT / Graph 상태를 노출.
// 어드민 헤더에서 5초 간격 폴링하여 인디케이터 표시.
import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';

export interface HealthResponse {
  status: 'healthy' | 'degraded' | 'unhealthy';
  graph_loaded: boolean;
  redis_connected: boolean;
  mqtt_connected: boolean;
  db_connected: boolean;
}

export async function getHealth(): Promise<HealthResponse> {
  const { data } = await api.get<HealthResponse>('/health');
  return data;
}

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: getHealth,
    refetchInterval: 5_000,
    retry: 0,
    // 헬스 자체 실패해도 에러로 다른 페이지 영향 주지 않게.
    refetchOnWindowFocus: false,
  });
}
