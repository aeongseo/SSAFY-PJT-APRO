import { useQuery } from '@tanstack/react-query';

import { FULLMAP_MOCK_APRILTAGS } from '@/constants/fullmapMock';
import { api } from '@/lib/api';
import type { AprilTagListResponse } from '@/types/api';

export async function getApriltags(): Promise<AprilTagListResponse> {
  const { data } = await api.get<AprilTagListResponse>('/apriltags');
  // 시연(C=1) 백엔드 응답에 풀맵 목 노드(id 10~51) 를 합쳐 풀맵 렌더링 일관성 유지.
  // 풀맵(C=7) 백엔드 응답에는 이미 id 10~51 이 있으므로 id 중복은 백엔드 우선으로 제거.
  const existing = new Set(data.items.map((t) => t.id));
  const merged = [
    ...data.items,
    ...FULLMAP_MOCK_APRILTAGS.filter((t) => !existing.has(t.id)),
  ];
  return { ...data, items: merged };
}

export function useApriltags() {
  return useQuery({
    queryKey: ['apriltags'],
    queryFn: getApriltags,
    // apriltag 좌표는 정적 데이터 — 한 번 받으면 거의 안 바뀜.
    staleTime: 1000 * 60 * 60, // 1 hour
  });
}
