// 새로 발생한 긴급 로그 감지 → 전역 toast.
//
// 주기적으로 /emergency-logs?resolved=false 를 폴링하고 (5초), 새 id 가 보이면
// 'error' toast 를 띄운다. 어드민 셸 레벨에서 mount 되어 모든 페이지에서 동작.
//
// 정책
//   - 페이지 첫 진입 시 기존 미해결 로그는 toast 하지 않는다 (조용히 기준점 설정)
//   - 그 이후 새로 발생한 로그만 toast
//   - toast 클릭 시 /admin/emergency 로 이동 (action 제공)
import { useQuery } from '@tanstack/react-query';
import { useEffect, useRef } from 'react';
import { toast } from 'sonner';
import { useNavigate } from 'react-router-dom';

import { getEmergencyLogs } from '@/api/emergency';
import type { EmergencyLogItem, EmergencyReason } from '@/types/api';

const REASON_LABEL: Record<EmergencyReason, string> = {
  sensor_error: '센서 오류',
  pair_disconnected: '페어 연결 끊김',
  alignment_failed: '정렬 실패',
  apriltag_timeout: 'AprilTag 타임아웃',
  path_deviation: '경로 이탈',
  manual_stop: '수동 정지',
};

export function useEmergencyNotifications() {
  const navigate = useNavigate();
  // 5s 폴링 — 새 미해결 로그 감지용 전용 쿼리 (다른 페이지의 useEmergencyLogs 캐시와 분리).
  const { data } = useQuery({
    queryKey: ['emergency-notifications'],
    queryFn: () => getEmergencyLogs({ resolved: false }),
    refetchInterval: 5_000,
    retry: 1,
  });

  // 첫 데이터 수신 시 기준점으로 사용 — 이후 새 id 만 toast.
  const baselineRef = useRef<Set<number> | null>(null);

  useEffect(() => {
    if (!data) return;
    const ids = new Set(data.items.map((l) => l.id));

    if (baselineRef.current == null) {
      // 첫 폴 — 기준점 설정만, toast 안 함.
      baselineRef.current = ids;
      return;
    }

    // 새로 추가된 항목만 toast.
    const baseline = baselineRef.current;
    const newOnes: EmergencyLogItem[] = data.items.filter((l) => !baseline.has(l.id));
    for (const log of newOnes) {
      const reasonLabel = REASON_LABEL[log.reason] ?? log.reason;
      toast.error(`긴급: ${reasonLabel}`, {
        description: `로봇 #${log.robot_id}${log.description ? ` — ${log.description}` : ''}`,
        duration: 10_000,
        action: {
          label: '보기',
          onClick: () => navigate('/admin/emergency'),
        },
      });
    }

    // 기준점 갱신 (다음 폴에서 또 중복 toast 안 되도록).
    baselineRef.current = ids;
  }, [data, navigate]);
}
