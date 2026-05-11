import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { SlotDetailResponse, SlotListResponse, SlotStatus } from '@/types/api';

export async function getSlots(status?: SlotStatus): Promise<SlotListResponse> {
  const { data } = await api.get<SlotListResponse>('/slots', {
    params: status ? { status } : undefined,
  });
  return data;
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
