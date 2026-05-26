import { useQuery } from '@tanstack/react-query';

import { FULLMAP_MOCK_SLOTS } from '@/constants/fullmapMock';
import { api } from '@/lib/api';
import type { SlotDetailResponse, SlotListResponse, SlotStatus } from '@/types/api';

export async function getSlots(status?: SlotStatus): Promise<SlotListResponse> {
  const { data } = await api.get<SlotListResponse>('/slots', {
    params: status ? { status } : undefined,
  });
  // 시연(C=1) 백엔드 응답에 풀맵 목 슬롯(26개, slot_id<0) 을 합친다.
  // 풀맵(C=7) 응답엔 같은 slot_code 가 이미 있으므로 slot_code 중복은 백엔드 우선 제거.
  const existingCodes = new Set(data.items.map((s) => s.slot_code));
  const additional = FULLMAP_MOCK_SLOTS.filter((s) => !existingCodes.has(s.slot_code));
  // status 필터가 걸려 있으면 목 데이터도 같은 status 만 노출.
  const filtered = status ? additional.filter((s) => s.status === status) : additional;
  const items = [...data.items, ...filtered];
  return {
    ...data,
    items,
    total_slots: data.total_slots + filtered.length,
    total_available:
      data.total_available + filtered.filter((s) => s.status === 'available').length,
  };
}

export function useSlots(status?: SlotStatus) {
  return useQuery({
    queryKey: ['slots', status ?? 'all'],
    queryFn: () => getSlots(status),
  });
}

export async function getSlotDetail(slotId: number): Promise<SlotDetailResponse> {
  const { data } = await api.get<SlotDetailResponse>(`/slots/${slotId}`);
  return data;
}

export function useSlotDetail(slotId: number | null | undefined) {
  return useQuery({
    queryKey: ['slot', slotId],
    queryFn: () => getSlotDetail(slotId as number),
    enabled: slotId != null,
  });
}
