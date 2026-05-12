// 로봇 API. 예영 BE (GET /robots, GET /robots/{id}) 명세 기반.
// 미구현 시 404. 호출자에서 폴백 처리.
import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { RobotDetailResponse, RobotListResponse } from '@/types/api';

export async function getRobots(): Promise<RobotListResponse> {
  const { data } = await api.get<RobotListResponse>('/robots');
  return data;
}

export function useRobots() {
  return useQuery({
    queryKey: ['robots'],
    queryFn: getRobots,
    retry: 1,
  });
}

export async function getRobot(robotId: number): Promise<RobotDetailResponse> {
  const { data } = await api.get<RobotDetailResponse>(`/robots/${robotId}`);
  return data;
}

export function useRobot(robotId: number | null | undefined) {
  return useQuery({
    queryKey: ['robot', robotId],
    queryFn: () => getRobot(robotId as number),
    enabled: robotId != null,
    retry: 1,
  });
}
