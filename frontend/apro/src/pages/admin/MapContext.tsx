// 어드민 셸 레벨 맵 컨텍스트.
//
// 맵을 모든 어드민 라우트의 배경으로 깔기 위해 데이터/상태를 layout 레벨로 끌어올렸다.
// - apriltags / slots / robots: layout 한 곳에서 fetch (페이지마다 재요청 방지)
// - 페어 그룹핑: 기존 SlotsPage 로직 동일
// - 선택 상태: 로봇 팝오버(selectedRobotId) / 슬롯 상세(selectedSlotId)
//
// 페이지(SlotsPage 등)는 useMapContext 로 데이터/상태를 소비하며,
// 자체적으로 ParkingMap 을 그리지 않는다.
import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';

import { useApriltags } from '@/api/apriltag';
import { useRobots } from '@/api/robot';
import { useSlots } from '@/api/slot';
import { FALLBACK_ROBOTS } from '@/constants/robots';
import type { RobotListItem } from '@/types/api';

export interface PairGroup {
  key: string;
  group: RobotListItem[];
}

interface MapContextValue {
  apriltagsQuery: ReturnType<typeof useApriltags>;
  slotsQuery: ReturnType<typeof useSlots>;
  robotsQuery: ReturnType<typeof useRobots>;
  pairs: PairGroup[];
  selectedRobotId: number | null;
  setSelectedRobotId: (id: number | null) => void;
  selectedSlotId: number | null;
  setSelectedSlotId: (id: number | null) => void;
}

const MapContext = createContext<MapContextValue | null>(null);

export function MapProvider({ children }: { children: ReactNode }) {
  const apriltagsQuery = useApriltags();
  const slotsQuery = useSlots();
  const robotsQuery = useRobots();
  const [selectedRobotId, setSelectedRobotId] = useState<number | null>(null);
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);

  // 추적할 로봇 목록 — BE 가 응답하면 그 결과, 아니면 폴백.
  const robots = robotsQuery.data?.items ?? FALLBACK_ROBOTS;

  // 페어 그룹핑 (SlotsPage 에서 옮겨온 로직).
  // robot.pair_robot_id 는 자기참조 FK 로 partner robot 의 id 를 가리킨다 (UNIQUE).
  // A.pair_robot_id = B.id 이면 두 로봇이 한 쌍.
  const pairs = useMemo<PairGroup[]>(() => {
    const byId = new Map<number, RobotListItem>();
    for (const r of robots) byId.set(r.robot_id, r);

    const result: PairGroup[] = [];
    const seen = new Set<number>();

    for (const r of robots) {
      if (seen.has(r.robot_id)) continue;
      seen.add(r.robot_id);

      const partner =
        r.pair_robot_id != null ? byId.get(r.pair_robot_id) : undefined;
      if (partner && !seen.has(partner.robot_id)) {
        seen.add(partner.robot_id);
        const sorted = [r, partner].sort((a, b) => a.robot_id - b.robot_id);
        result.push({
          key: `pair-${sorted[0].robot_id}-${sorted[1].robot_id}`,
          group: sorted,
        });
      } else {
        result.push({ key: `solo-${r.robot_id}`, group: [r] });
      }
    }
    return result;
  }, [robots]);

  const value = useMemo<MapContextValue>(
    () => ({
      apriltagsQuery,
      slotsQuery,
      robotsQuery,
      pairs,
      selectedRobotId,
      setSelectedRobotId,
      selectedSlotId,
      setSelectedSlotId,
    }),
    [apriltagsQuery, slotsQuery, robotsQuery, pairs, selectedRobotId, selectedSlotId],
  );

  return <MapContext.Provider value={value}>{children}</MapContext.Provider>;
}

// MapProvider 컴포넌트와 같은 파일에 두는 게 응집도 높음. 별도 파일 분리는 import
// 그래프만 키우고 가독성에 손해. react-refresh 는 HMR 한정 경고라 prod 영향 없음.
// eslint-disable-next-line react-refresh/only-export-components
export function useMapContext(): MapContextValue {
  const ctx = useContext(MapContext);
  if (!ctx) {
    throw new Error('useMapContext must be used within MapProvider');
  }
  return ctx;
}
