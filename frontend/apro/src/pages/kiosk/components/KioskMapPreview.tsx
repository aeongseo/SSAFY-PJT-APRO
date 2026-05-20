// 키오스크 결과 화면용 맵 미리보기.
//
// 배정 슬롯을 하이라이트하고 시연용 고정 경로를 polyline + CarMarker 로 표시한다.
//
// 인증 제약:
//   /apriltags, /parking/records/{id}, /tasks/{id} 가 INFRA-292 로 admin-only 가 되어
//   비인증 키오스크에선 401. 따라서 정적 FULLMAP_MOCK_APRILTAGS + public /slots 만으로
//   맵을 그리고, 경로는 BE 의 task.path 대신 시연용 하드코딩 경로를 사용한다.
//
// 하드코딩 경로 (시연 임박 — BE kiosk-readable variant 노출 시 동적 경로로 교체):
//   - 입차: entry(0, 0.875) → corr_p1 → P1-7 → P1-6 → P1-5
//   - 출차: P4-2 → P4-3 → ... → P4-7 → corr_p4 → aisle2_r → corr_p3 → corr_p2 → exit
//   좌표는 backend/apro/graph/builder.py 의 build_node_specs(7) 및 FULLMAP_MOCK_APRILTAGS
//   와 일치한다.
import CarMarker from '@/components/map/CarMarker';
import ParkingMap from '@/components/map/ParkingMap';
import PathPolyline from '@/components/map/PathPolyline';
import { useSlots } from '@/api/slot';
import { FULLMAP_MOCK_APRILTAGS } from '@/constants/fullmapMock';
import type { TaskPathPoint } from '@/types/api';

// 시연용 고정 경로 — entry zone(0, 0.875) → P1-5 slot.
const DEMO_ENTRY_PATH: TaskPathPoint[] = [
  { pos_x:  0.000, pos_y:  0.875 }, // entry (id 3)
  { pos_x: -0.875, pos_y:  0.875 }, // corr_p1 (id 2)
  { pos_x: -1.575, pos_y:  0.875 }, // P1 col 6 (id 1)
  { pos_x: -2.075, pos_y:  0.875 }, // P1 col 5 (id 15) — P1-6
  { pos_x: -2.575, pos_y:  0.875 }, // P1 col 4 (id 14) — P1-5
];

// 시연용 고정 경로 — P4-2 slot → exit zone(0, -0.875).
const DEMO_EXIT_PATH: TaskPathPoint[] = [
  { pos_x: -4.075, pos_y: -3.475 }, // P4 col 1 — P4-2
  { pos_x: -3.575, pos_y: -3.475 }, // P4 col 2
  { pos_x: -3.075, pos_y: -3.475 }, // P4 col 3
  { pos_x: -2.575, pos_y: -3.475 }, // P4 col 4
  { pos_x: -2.075, pos_y: -3.475 }, // P4 col 5
  { pos_x: -1.575, pos_y: -3.475 }, // P4 col 6
  { pos_x: -0.875, pos_y: -3.475 }, // corr_p4 (id 51)
  { pos_x: -0.875, pos_y: -2.600 }, // aisle2_r (id 49)
  { pos_x: -0.875, pos_y: -1.725 }, // corr_p3 (id 50)
  { pos_x: -0.875, pos_y: -0.875 }, // corr_p2 (id 8)
  { pos_x:  0.000, pos_y: -0.875 }, // exit (id 9)
];

interface Props {
  /** 'slot' = 입차(entry→slot), 'exit' = 출차(slot→exit). */
  destination: 'slot' | 'exit';
  /** 배정 슬롯 id — 강조 표시용 (출차 시 null). */
  slotId: number | null;
}

export default function KioskMapPreview({ destination, slotId }: Props) {
  const slotsQuery = useSlots();

  if (!slotsQuery.data) {
    return (
      <div className="w-full aspect-square bg-slate-800 rounded-xl flex items-center justify-center shadow-md">
        <p className="text-slate-400">맵 불러오는 중…</p>
      </div>
    );
  }

  const path = destination === 'slot' ? DEMO_ENTRY_PATH : DEMO_EXIT_PATH;

  // 맵 자체는 아스팔트 톤(다크) 유지 — 키오스크 라이트 페이지 안에서도 "별도 모니터 뷰" 느낌.
  return (
    <div className="w-full aspect-square bg-slate-800 rounded-xl overflow-hidden shadow-md">
      <ParkingMap
        apriltags={FULLMAP_MOCK_APRILTAGS}
        slots={slotsQuery.data.items}
        highlightedSlotId={slotId}
        className="w-full h-full"
      >
        {() => (
          <>
            <PathPolyline path={path} />
            <CarMarker path={path} durationMs={8000} />
          </>
        )}
      </ParkingMap>
    </div>
  );
}
