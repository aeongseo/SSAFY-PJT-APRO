// 태스크 API.
// 명세상 GET /tasks/{task_id} 가 path 를 반환하지만, 백엔드 구현은 예영 담당으로
// 아직 미구현일 수 있다. 호출 실패 시 호출자에서 폴백 로직으로 처리한다.
import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { TaskDetailResponse } from '@/types/api';

export async function getTaskDetail(taskId: number): Promise<TaskDetailResponse> {
  const { data } = await api.get<TaskDetailResponse>(`/tasks/${taskId}`);
  return data;
}

export function useTaskDetail(taskId: number | null | undefined) {
  return useQuery({
    queryKey: ['task', taskId],
    queryFn: () => getTaskDetail(taskId as number),
    enabled: taskId != null,
    // 미구현 시 404가 자주 발생할 수 있어 재시도 1회로 제한.
    retry: 1,
  });
}
