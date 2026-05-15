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
  status?: string;
  date_from?: string;
  date_to?: string;
  license_plate?: string;
  page?: number;
  size?: number;
}): Promise<RecordListResponse> {
  const { data } = await api.get<RecordListResponse>('/parking/records', { params });
  return data;
}

export function useRecords(params?: Parameters<typeof getRecords>[0]) {
  return useQuery({
    queryKey: ['records', params],
    queryFn: () => getRecords(params),
  });
}
