// frontend\apro\src\api\record.ts

import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { RecordDetailResponse, RecordListResponse } from '@/types/api';

// list + detail N+1 보강을 안전하게 (직렬 + throttle) 수행하는 헬퍼.
// 배포 BE 가 detail 동시 100개를 못 견뎌 503 폭주가 나서 도입.
// AdminLayout mount 시 사전 prefetch 로 워밍, 페이지는 5분 staleTime 캐시 hit.
//
// queryKey 는 page 들이 동일하게 쓰도록 여기서 통일한다.
//   ['records-detailed', { date_from?, date_to?, size }]
export type DetailedListParams = {
  date_from?: string | null;
  date_to?: string | null;
  size?: number;
};

export function recordsDetailedQueryKey(params: DetailedListParams) {
  // 키 안정성 — undefined/null 정규화.
  const normalized = {
    date_from: params.date_from ?? null,
    date_to: params.date_to ?? null,
    size: params.size ?? 100,
  };
  return ['records-detailed', normalized] as const;
}

const DETAIL_THROTTLE_MS = 150;

export async function fetchRecordsWithDetails(
  params: DetailedListParams,
): Promise<{ total: number; items: RecordDetailResponse[] }> {
  const list = await getRecords({
    date_from: params.date_from ?? undefined,
    date_to: params.date_to ?? undefined,
    size: params.size ?? 100,
  });
  const items: RecordDetailResponse[] = [];
  for (let i = 0; i < list.items.length; i++) {
    items.push(await getRecord(list.items[i].record_id));
    if (i < list.items.length - 1) {
      await new Promise((r) => setTimeout(r, DETAIL_THROTTLE_MS));
    }
  }
  return { total: list.total, items };
}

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
