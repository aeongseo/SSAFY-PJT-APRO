// 로봇 상세 페이지용 미니맵 카드.
//
// 전체 주차장 맵에서 해당 로봇 주변만 확대해 작은 카드로 보여주고,
// 클릭하면 /admin/slots?robot=<id> 로 이동하여 슬롯 맵에서 해당 로봇 팝오버를 자동 표시한다.
//
// 데이터는 MapProvider 에서 fetch 된 apriltags / slots 를 그대로 재사용한다 (중복 요청 방지).
import { useNavigate } from 'react-router-dom';

import ParkingMap from '@/components/map/ParkingMap';
import RobotMarker from '@/components/map/RobotMarker';
import type { RobotStatus } from '@/types/api';

import { useMapContext } from '../MapContext';

interface Props {
  robotId: number;
  pos_x: number;
  pos_y: number;
  heading: number;
  status?: RobotStatus | null;
}

// 로봇 중심으로 ±WINDOW_HALF_M 만큼만 확대해 표시 (m 단위).
// 값이 작을수록 확대됨. 시연맵(전체 ~3×2m) 기준 1.0 이면 주변 슬롯 1~2개가 보임.
const WINDOW_HALF_M = 1.2;

export default function RobotLocationMiniMap({
  robotId,
  pos_x,
  pos_y,
  heading,
  status,
}: Props) {
  const navigate = useNavigate();
  const { apriltagsQuery, slotsQuery } = useMapContext();

  // 로봇 중심 정사각형 viewBox. SVG y 축 반전 적용.
  const bounds = {
    minX: pos_x - WINDOW_HALF_M,
    maxX: pos_x + WINDOW_HALF_M,
    minY: -pos_y - WINDOW_HALF_M,
    maxY: -pos_y + WINDOW_HALF_M,
    width: 2 * WINDOW_HALF_M,
    height: 2 * WINDOW_HALF_M,
  };

  return (
    <button
      type="button"
      onClick={() => navigate(`/admin/slots?robot=${robotId}`)}
      className="block w-full bg-slate-800 border border-slate-700 hover:border-sky-500/40 rounded-xl p-3 transition-colors group text-left"
    >
      <div className="flex items-baseline justify-between mb-2 px-2 pt-1">
        <p className="text-xs text-slate-500">현재 위치</p>
        <p className="text-xs text-sky-400 group-hover:text-sky-300">→ 전체 맵 보기</p>
      </div>
      <div className="aspect-square w-full bg-slate-800 rounded-lg overflow-hidden">
        {apriltagsQuery.data && slotsQuery.data ? (
          <ParkingMap
            apriltags={apriltagsQuery.data.items}
            slots={slotsQuery.data.items}
            boundsOverride={bounds}
            className="w-full h-full"
          >
            {() => (
              <RobotMarker
                pos_x={pos_x}
                pos_y={pos_y}
                heading={heading}
                status={status ?? undefined}
              />
            )}
          </ParkingMap>
        ) : (
          <div className="w-full h-full flex items-center justify-center text-xs text-slate-500">
            맵 로딩 중…
          </div>
        )}
      </div>
    </button>
  );
}
