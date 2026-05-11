// 입출차 API 호출 및 React Query 훅.
import { useMutation } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type {
  ParkingEntryRequest,
  ParkingEntryResponse,
  ParkingExitRequest,
  ParkingExitResponse,
} from '@/types/api';

// ── 입차 ──────────────────────────────────────────────────────────────────────

export async function postParkingEntry(
  body: ParkingEntryRequest,
): Promise<ParkingEntryResponse> {
  const { data } = await api.post<ParkingEntryResponse>('/parking/entry', body);
  return data;
}

export function useParkingEntry() {
  return useMutation({
    mutationFn: postParkingEntry,
  });
}

// ── 출차 ──────────────────────────────────────────────────────────────────────

export async function postParkingExit(
  body: ParkingExitRequest,
): Promise<ParkingExitResponse> {
  const { data } = await api.post<ParkingExitResponse>('/parking/exit', body);
  return data;
}

export function useParkingExit() {
  return useMutation({
    mutationFn: postParkingExit,
  });
}
