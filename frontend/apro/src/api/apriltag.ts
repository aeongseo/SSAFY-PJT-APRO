import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { AprilTagListResponse } from '@/types/api';

export async function getApriltags(): Promise<AprilTagListResponse> {
  const { data } = await api.get<AprilTagListResponse>('/apriltags');
  return data;
}

export function useApriltags() {
  return useQuery({
    queryKey: ['apriltags'],
    queryFn: getApriltags,
    // apriltag 좌표는 정적 데이터 — 한 번 받으면 거의 안 바뀜.
    staleTime: 1000 * 60 * 60, // 1 hour
  });
}
