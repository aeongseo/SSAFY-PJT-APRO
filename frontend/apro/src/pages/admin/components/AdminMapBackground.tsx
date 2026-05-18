// 어드민 main 영역에 깔리는 맵 배경.
//
// 카카오맵 / 네비 앱 스타일: 페이지 카드가 이 위에 떠있다.
// 사이드바·헤더가 맵을 가리지 않도록 main 영역(top-[5.5rem] left-[17rem] right-4 bottom-4)
// 과 동일한 위치에 깔린다.
// 데이터/상태는 MapContext 에서 받고, 자체 ParkingMap + 슬롯 클릭 영역 + 페어 오버레이를 렌더.
//
// 클릭 정책
//   - 배경 클릭(div) → selectedRobotId=null (팝오버 닫기)
//   - 슬롯 rect 클릭 → selectedSlotId 갱신, 팝오버 닫기 방지(stopPropagation)
//   - 로봇 마커 클릭 → selectedRobotId 갱신 (PairLayer 내부에서 처리)
//
// 페이지가 main 컨테이너를 pointer-events-none 으로 만든 경우에만 빈 공간 클릭이
// 이 배경 레이어까지 도달한다. (예: SlotsPage 가 그렇게 한다.)
import { isMockSlotId } from '@/constants/fullmapMock';
import ParkingMap from '@/components/map/ParkingMap';

import { useMapContext } from '../MapContext';
import PairLayer from './PairLayer';

export default function AdminMapBackground() {
  const {
    apriltagsQuery,
    slotsQuery,
    pairs,
    selectedRobotId,
    setSelectedRobotId,
    selectedSlotId,
    setSelectedSlotId,
  } = useMapContext();

  // main 영역 좌표와 일치: 사이드바·헤더 카드의 빈틈을 침범하지 않는다.
  // 슬롯 드로어가 열리면 right 가 드로어 폭(w-80=320px) + 좌측 간격(16px) 만큼 늘어나
  // 맵이 드로어 뒤에 가려지지 않고 자연스럽게 좁아진다.
  const drawerOpen = selectedSlotId != null;
  const positionClass = `absolute top-[5.5rem] left-[17rem] bottom-4 transition-[right] duration-300 ease-out ${
    drawerOpen ? 'right-[21.5rem]' : 'right-4'
  }`;

  if (!apriltagsQuery.data || !slotsQuery.data) {
    return <div className={`${positionClass} bg-zinc-900/60 rounded-2xl`} />;
  }

  return (
    <div
      className={`${positionClass} bg-zinc-900/60 rounded-2xl overflow-hidden`}
      onClick={() => setSelectedRobotId(null)}
    >
      <ParkingMap
        apriltags={apriltagsQuery.data.items}
        slots={slotsQuery.data.items}
        highlightedSlotId={selectedSlotId}
        className="w-full h-full"
      >
        {(bounds) => (
          <>
            {/* 슬롯 클릭 영역 — 목 슬롯(slot_id<0) 은 BE detail 불가 → 비활성화 */}
            {slotsQuery.data!.items.map((slot) => {
              if (isMockSlotId(slot.slot_id)) return null;
              const tag = apriltagsQuery.data!.items.find(
                (a) => a.id === slot.apriltag_id,
              );
              if (!tag) return null;
              return (
                <rect
                  key={`click-${slot.slot_id}`}
                  x={tag.pos_x - 0.25}
                  y={-tag.pos_y - 0.425}
                  width={0.5}
                  height={0.85}
                  fill="transparent"
                  className="cursor-pointer"
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelectedSlotId(slot.slot_id);
                  }}
                />
              );
            })}

            {/* 페어 오버레이 — 선택된 로봇이 속한 페어를 맨 뒤에 그려 팝오버를 위로 */}
            {[...pairs]
              .sort((a, b) => {
                const aHas = a.group.some((r) => r.robot_id === selectedRobotId);
                const bHas = b.group.some((r) => r.robot_id === selectedRobotId);
                return (aHas ? 1 : 0) - (bHas ? 1 : 0);
              })
              .map((p) => (
                <PairLayer
                  key={p.key}
                  robots={p.group}
                  bounds={bounds}
                  selectedRobotId={selectedRobotId}
                  onSelectRobot={setSelectedRobotId}
                  onClosePopover={() => setSelectedRobotId(null)}
                />
              ))}
          </>
        )}
      </ParkingMap>
    </div>
  );
}
