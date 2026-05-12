// 주차 슬롯 상태 변경 스트림 구독.
//
// slot_status_changed 이벤트를 받을 때마다 react-query 캐시(['slots'] 등) 를 무효화해
// 화면에 자동 반영한다. 별도 상태는 보유하지 않는다 (캐시가 진실의 원천).
import { useQueryClient } from '@tanstack/react-query';

import { useWebSocket } from '@/hooks/useWebSocket';
import type { WsParkingStatusMessage } from '@/types/api';

export function useParkingStatusStream() {
  const queryClient = useQueryClient();

  useWebSocket<WsParkingStatusMessage>('/ws/parking/status', {
    onMessage: () => {
      // 슬롯 목록과 상세 모두 무효화 → 변경 시각 직후 재조회로 정확한 상태 표시.
      queryClient.invalidateQueries({ queryKey: ['slots'] });
      queryClient.invalidateQueries({ queryKey: ['slot'] });
      // 입출차 record 도 영향 받을 수 있어 함께 갱신.
      queryClient.invalidateQueries({ queryKey: ['records'] });
      queryClient.invalidateQueries({ queryKey: ['record'] });
    },
  });
}
