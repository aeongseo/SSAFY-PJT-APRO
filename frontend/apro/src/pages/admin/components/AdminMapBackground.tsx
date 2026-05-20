// 어드민 main 영역에 깔리는 맵 배경.
//
// 카카오맵 / 네비 앱 스타일: 페이지 카드가 이 위에 떠있다.
// 사이드바·헤더가 맵을 가리지 않도록 main 영역(top-[5.5rem] left-[17rem] right-4 bottom-4)
// 과 동일한 위치에 깔린다.
// 데이터/상태는 MapContext 에서 받고, 자체 ParkingMap + 슬롯 클릭 영역 + 페어 오버레이를 렌더.
//
// Zoom / Pan
//   - 마우스 휠 → 커서 위치 기준 확대/축소 (SVG getScreenCTM 으로 정확한 앵커링)
//   - 좌클릭 드래그 → 팬
//   - 드래그 임계값(3px) 초과 시 onClickCapture 단계에서 click 전파 차단
//     (드래그 후 click 으로 슬롯이 선택되거나 팝오버가 닫히는 부작용 방지)
//   - 우측 상단 "리셋" 버튼으로 초기 viewBox 로 복귀
//
// 클릭 정책
//   - 배경 클릭(div) → selectedRobotId=null (팝오버 닫기) — 단, 드래그 후엔 무시
//   - 슬롯 rect 클릭 → selectedSlotId 갱신, 팝오버 닫기 방지(stopPropagation)
//   - 로봇 마커 클릭 → selectedRobotId 갱신 (PairLayer 내부)
import { Maximize2 } from 'lucide-react';
import { useMemo, useRef, useState } from 'react';

import ParkingMap, {
  computeBounds,
  type ParkingMapBounds,
} from '@/components/map/ParkingMap';
import { isMockSlotId } from '@/constants/fullmapMock';

import { useMapContext } from '../MapContext';
import EntryZoneCars from './EntryZoneCars';
import PairLayer from './PairLayer';

// zoom 한계: 초기 폭 대비 0.2x ~ 4x.
const MIN_ZOOM = 0.2;
const MAX_ZOOM = 4;
const ZOOM_STEP = 1.15;
// 드래그로 간주하기 시작하는 픽셀 임계값.
const DRAG_THRESHOLD_PX = 3;

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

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

  const apriltagsData = apriltagsQuery.data;
  const slotsData = slotsQuery.data;

  // 기준 bounds — apriltags 로부터 1회 계산. zoom/pan 리셋 시 복귀 대상.
  // 데이터가 없을 때도 default 를 반환해 항상 non-null 로 유지 → 자식 컴포넌트 prop 타입 단순화.
  const baseBounds = useMemo<ParkingMapBounds>(
    () =>
      apriltagsData
        ? computeBounds(apriltagsData.items)
        : { minX: 0, maxX: 1, minY: 0, maxY: 1, width: 1, height: 1 },
    [apriltagsData],
  );

  // 사용자 zoom/pan 결과만 보관 — null 이면 baseBounds 그대로 표시.
  // (이전엔 viewBounds 를 baseBounds 로 syncing 하는 useEffect 가 있었으나
  //  setState-in-effect cascading-render 경고 회피 + 의미적 단순화 목적으로
  //  override 가 있을 때만 우선하는 패턴으로 정리. INFRA-303.)
  const [viewOverride, setViewOverride] = useState<ParkingMapBounds | null>(null);
  const effectiveBounds = viewOverride ?? baseBounds;

  // SVG ref — getScreenCTM 으로 화면 좌표 → SVG 좌표 변환에 사용.
  const svgRef = useRef<SVGSVGElement>(null);

  // 드래그 상태. 렌더에 영향 없으므로 ref 로 보관.
  const isDraggingRef = useRef(false);
  const dragMovedRef = useRef(false);
  const lastPosRef = useRef<{ x: number; y: number } | null>(null);

  function screenToSvg(clientX: number, clientY: number) {
    const svg = svgRef.current;
    if (!svg) return null;
    const pt = svg.createSVGPoint();
    pt.x = clientX;
    pt.y = clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;
    return pt.matrixTransform(ctm.inverse());
  }

  function handleWheel(e: React.WheelEvent) {
    if (!effectiveBounds || !baseBounds) return;
    const svgPt = screenToSvg(e.clientX, e.clientY);
    if (!svgPt) return;

    // wheel down (deltaY>0) = zoom out, wheel up = zoom in.
    const factor = e.deltaY > 0 ? ZOOM_STEP : 1 / ZOOM_STEP;
    const desiredWidth = effectiveBounds.width * factor;
    const minWidth = baseBounds.width / MAX_ZOOM;
    const maxWidth = baseBounds.width / MIN_ZOOM;
    const newWidth = clamp(desiredWidth, minWidth, maxWidth);
    const scaleApplied = newWidth / effectiveBounds.width;
    const newHeight = effectiveBounds.height * scaleApplied;

    // svgPt 가 zoom 후에도 같은 화면 픽셀에 머무르도록 minX/minY 보정.
    const ratioX = (svgPt.x - effectiveBounds.minX) / effectiveBounds.width;
    const ratioY = (svgPt.y - effectiveBounds.minY) / effectiveBounds.height;
    const newMinX = svgPt.x - ratioX * newWidth;
    const newMinY = svgPt.y - ratioY * newHeight;

    setViewOverride({
      minX: newMinX,
      minY: newMinY,
      maxX: newMinX + newWidth,
      maxY: newMinY + newHeight,
      width: newWidth,
      height: newHeight,
    });
  }

  function handleMouseDown(e: React.MouseEvent) {
    if (e.button !== 0) return; // 좌클릭만
    isDraggingRef.current = true;
    dragMovedRef.current = false;
    lastPosRef.current = { x: e.clientX, y: e.clientY };
  }

  function handleMouseMove(e: React.MouseEvent) {
    if (!isDraggingRef.current) return;
    const last = lastPosRef.current;
    const svg = svgRef.current;
    if (!last || !svg || !effectiveBounds) return;

    const dxPx = e.clientX - last.x;
    const dyPx = e.clientY - last.y;
    if (
      !dragMovedRef.current &&
      (Math.abs(dxPx) > DRAG_THRESHOLD_PX || Math.abs(dyPx) > DRAG_THRESHOLD_PX)
    ) {
      dragMovedRef.current = true;
    }

    // 픽셀 delta → SVG 단위 delta. preserveAspectRatio="meet" 이라 scaleX==scaleY 가정.
    const rect = svg.getBoundingClientRect();
    const dxSvg = (dxPx / rect.width) * effectiveBounds.width;
    const dySvg = (dyPx / rect.height) * effectiveBounds.height;

    // override 가 없는 (= baseBounds 표시 중) 상태에서 드래그 시작 시 현재 baseBounds 를
    // override 의 시작점으로 잡는다. 이미 override 가 있으면 그걸 이어서 평행 이동.
    setViewOverride((prev) => {
      const b = prev ?? baseBounds;
      return {
        ...b,
        minX: b.minX - dxSvg,
        maxX: b.maxX - dxSvg,
        minY: b.minY - dySvg,
        maxY: b.maxY - dySvg,
      };
    });

    lastPosRef.current = { x: e.clientX, y: e.clientY };
  }

  function handleMouseUp() {
    isDraggingRef.current = false;
    lastPosRef.current = null;
    // dragMovedRef 는 click capture 단계에서 검사 후 리셋한다.
  }

  function handleClickCapture(e: React.MouseEvent) {
    if (dragMovedRef.current) {
      e.stopPropagation();
      dragMovedRef.current = false;
    }
  }

  function handleResetView() {
    // override 만 비우면 effectiveBounds 가 자동으로 baseBounds 로 돌아간다.
    setViewOverride(null);
  }

  // main 영역 좌표와 일치: 사이드바·헤더 카드의 빈틈을 침범하지 않는다.
  // 슬롯 드로어가 열리면 right 가 드로어 폭(w-80=320px) + 좌측 간격(16px) 만큼 늘어나
  // 맵이 드로어 뒤에 가려지지 않고 자연스럽게 좁아진다.
  const drawerOpen = selectedSlotId != null;
  const positionClass = `absolute top-[5.5rem] left-[17rem] bottom-4 transition-[right] duration-300 ease-out ${
    drawerOpen ? 'right-[21.5rem]' : 'right-4'
  }`;

  if (!apriltagsData || !slotsData || !effectiveBounds) {
    return <div className={`${positionClass} bg-slate-800/60 rounded-2xl`} />;
  }

  // override 가 있으면 사용자가 zoom/pan 한 상태.
  const isZoomedOrPanned = viewOverride != null;

  return (
    <div
      className={`${positionClass} bg-slate-800/60 rounded-2xl overflow-hidden cursor-grab active:cursor-grabbing`}
      onClick={() => setSelectedRobotId(null)}
      onClickCapture={handleClickCapture}
      onWheel={handleWheel}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
    >
      <ParkingMap
        apriltags={apriltagsData.items}
        slots={slotsData.items}
        highlightedSlotId={selectedSlotId}
        boundsOverride={effectiveBounds}
        svgRef={svgRef}
        className="w-full h-full"
      >
        {(bounds) => (
          <>
            {/* 슬롯 클릭 영역 — 목 슬롯(slot_id<0) 은 BE detail 불가 → 비활성화 */}
            {slotsData.items.map((slot) => {
              if (isMockSlotId(slot.slot_id)) return null;
              const tag = apriltagsData.items.find(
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

            {/* 입차 zone 대기 차량 — 슬롯 클릭과 페어 마커 사이 z-order */}
            <EntryZoneCars apriltags={apriltagsData.items} />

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
                  baseBounds={baseBounds}
                  selectedRobotId={selectedRobotId}
                  onSelectRobot={setSelectedRobotId}
                  onClosePopover={() => setSelectedRobotId(null)}
                />
              ))}
          </>
        )}
      </ParkingMap>

      {/* 리셋 버튼 — zoom/pan 이 적용된 상태에서만 표시 */}
      {isZoomedOrPanned && (
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            handleResetView();
          }}
          className="absolute top-3 right-3 bg-slate-800/80 hover:bg-slate-700 border border-slate-600 hover:border-slate-600 rounded-lg p-2 text-slate-300 hover:text-white transition-colors shadow-lg"
          aria-label="맵 초기화"
          title="맵 초기 화면으로"
        >
          <Maximize2 className="w-4 h-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
