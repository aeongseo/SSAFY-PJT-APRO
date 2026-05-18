// frontend\apro\src\api\record.ts

import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { RecordDetailResponse, RecordListResponse } from '@/types/api';

export async function getRecord(recordId: number): Promise<RecordDetailResponse> {
  const { data } = await api.get<RecordDetailResponse>(`/parking/records/${recordId}`);
  return data;
}

export function useRecord(
  recordId: number | null | undefined,
  options?: { refetchInterval?: number | false },
) {
  return useQuery({
    queryKey: ['record', recordId],
    queryFn: () => getRecord(recordId as number),
    enabled: recordId != null,
    refetchInterval: options?.refetchInterval,
  });
}

export async function getRecords(params?: {
  status?: string | null;
  date_from?: string | null;
  date_to?: string | null;
  license_plate?: string | null;
  page?: number;
  size?: number;
}): Promise<RecordListResponse> {
  // null·undefined 값은 BE 에 보내지 않는다. axios 가 null 을 그대로 직렬화해
  // ?status=null 같은 쿼리스트링이 생기면 BE pydantic 이 파싱에 실패한다.
  // (emergency 와 동일 패턴.)
  const cleaned: Record<string, unknown> = {};
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== null && v !== undefined) cleaned[k] = v;
    }
  }
  const { data } = await api.get<RecordListResponse>('/parking/records', { params: cleaned });
  return data;
}

export function useRecords(params?: Parameters<typeof getRecords>[0]) {
  return useQuery({
    queryKey: ['records', params],
    queryFn: () => getRecords(params),
  });
}
