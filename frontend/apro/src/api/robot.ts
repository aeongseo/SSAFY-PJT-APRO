// 로봇 API. BE (GET /robots, GET /robots/{id}, GET /robots/{id}/history,
// POST /robots/{id}/estop, POST /robots/{id}/resume) 명세 기반.
// 미구현 엔드포인트는 호출자에서 폴백/에러 처리.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type {
  EstopRequest,
  EstopResponse,
  ResumeResponse,
  RobotDetailResponse,
  RobotHistoryResponse,
  RobotListResponse,
} from '@/types/api';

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

export async function getRobotHistory(
  robotId: number,
  params?: { from?: string; to?: string; limit?: number },
): Promise<RobotHistoryResponse> {
  const { data } = await api.get<RobotHistoryResponse>(
    `/robots/${robotId}/history`,
    { params },
  );
  return data;
}

export function useRobotHistory(
  robotId: number | null | undefined,
  params?: { from?: string; to?: string; limit?: number },
) {
  return useQuery({
    queryKey: ['robot-history', robotId, params],
    queryFn: () => getRobotHistory(robotId as number, params),
    enabled: robotId != null,
    retry: 1,
  });
}

// ── E-stop / Resume ───────────────────────────────────────────────────────────

export async function postRobotEstop(
  robotId: number,
  body?: EstopRequest,
): Promise<EstopResponse> {
  const { data } = await api.post<EstopResponse>(
    `/robots/${robotId}/estop`,
    body ?? {},
  );
  return data;
}

export function useRobotEstop(robotId: number | null | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body?: EstopRequest) => postRobotEstop(robotId as number, body),
    onSuccess: () => {
      // 응답 후에도 WS 가 곧 status 변경을 전달하지만, 즉각 UI 반영을 위해 캐시 무효화.
      queryClient.invalidateQueries({ queryKey: ['robot', robotId] });
      queryClient.invalidateQueries({ queryKey: ['robots'] });
    },
  });
}

export async function postRobotResume(robotId: number): Promise<ResumeResponse> {
  const { data } = await api.post<ResumeResponse>(`/robots/${robotId}/resume`);
  return data;
}

export function useRobotResume(robotId: number | null | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => postRobotResume(robotId as number),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['robot', robotId] });
      queryClient.invalidateQueries({ queryKey: ['robots'] });
    },
  });
}
