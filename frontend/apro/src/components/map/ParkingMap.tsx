// 주차장 맵 SVG 컴포넌트.
//
// AprilTag 좌표 + 슬롯 정보를 받아 SVG 로 렌더링한다.
// children prop 으로 추가 오버레이(경로, 차량 마커, 로봇 마커 등) 를 받는다.
//
// 좌표계: BE 의 pos_x, pos_y 는 실세계 미터 단위. SVG 에 그릴 때는
// 모든 노드 좌표의 min/max 로 viewBox 를 잡고 padding 을 더한다.
import { useMemo, type ReactNode, type Ref } from 'react';

import type { AprilTagItem, SlotItem } from '@/types/api';

export interface ParkingMapBounds {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
  width: number;
  height: number;
}

interface Props {
  apriltags: AprilTagItem[];
  slots: SlotItem[];
  /** 강조 표시할 슬롯 id (예: 입차로 배정된 슬롯). 색깔 다르게 표시. */
  highlightedSlotId?: number | null;
  /** viewBox 를 강제로 지정하고 싶을 때 사용 (예: 로봇 미니맵, zoom/pan). 미지정 시 apriltags 로 자동 계산. */
  boundsOverride?: ParkingMapBounds;
  /** SVG 엘리먼트 ref — zoom/pan 핸들러에서 getScreenCTM 으로 정확한 좌표 변환을 위해 사용. */
  svgRef?: Ref<SVGSVGElement>;
  /** 추가 오버레이(경로, 마커 등) — bounds 정보를 받아 자기 좌표 변환을 수행한다. */
  children?: (bounds: ParkingMapBounds) => ReactNode;
  className?: string;
}

// 외부에서 동일 로직으로 base bounds 를 계산할 수 있게 유틸로 노출.
// 별도 파일로 분리하면 import 그래프가 늘어나고 가독성이 떨어져 같은 파일에 둔다.
// react-refresh 는 HMR 한정 경고라 prod 영향 없음 — 의도적으로 비활성화.
// eslint-disable-next-line react-refresh/only-export-components
export function computeBounds(
  apriltags: AprilTagItem[],
  padding = PADDING,
): ParkingMapBounds {
  if (apriltags.length === 0) {
    return { minX: 0, maxX: 1, minY: 0, maxY: 1, width: 1, height: 1 };
  }
  const xs = apriltags.map((a) => a.pos_x);
  const screenYs = apriltags.map((a) => -a.pos_y);
  const minX = Math.min(...xs) - padding;
  const maxX = Math.max(...xs) + padding;
  const minY = Math.min(...screenYs) - padding;
  const maxY = Math.max(...screenYs) + padding;
  return { minX, maxX, minY, maxY, width: maxX - minX, height: maxY - minY };
}

// SVG 좌표 단위는 BE 의 m 단위 그대로. 실제 주차 격자 치수에 맞춰 사이즈 책정.
const PADDING = 0.5;    // viewBox 여백
// 주차 슬롯: 가로 0.5m × 세로 0.85m
const SLOT_W = 0.5;
const SLOT_H = 0.85;
// Entry/Standby/Exit: 가로 0.85m × 세로 0.5m (슬롯과 가로세로 반전)
const ZONE_W = 0.85;
const ZONE_H = 0.5;

const ZONE_COLORS: Record<string, string> = {
  entry: 'fill-sky-500',
  exit: 'fill-rose-500',
  standby: 'fill-violet-500',
};

// 슬롯 내부 채움 — 실제 주차장처럼 도색선만 강조하고 슬롯 자체는 비워두는 톤.
// (occupied 는 차량 SVG 가 따로 들어가므로 fill 없이 outline 만)
const SLOT_STATUS_FILL: Record<string, string> = {
  available: 'fill-emerald-500/10',
  reserved: 'fill-amber-400/25',
  occupied: 'fill-transparent',
};

// 차량 색상 팔레트 — slot_id 기반으로 deterministic 하게 선택.
// 일반 도색(은/흰/검) + 강조색(red/blue) 으로 시각 다양성.
const CAR_BODY_COLORS = [
  'fill-slate-300',   // 은색
  'fill-slate-100',   // 흰색
  'fill-slate-700',   // 짙은 회색/검정
  'fill-rose-700',    // 빨강
  'fill-sky-700',     // 파랑
];
function pickCarColor(slotId: number): string {
  // 음수(목 슬롯) 도 안정적으로 매핑.
  const i = Math.abs(slotId) % CAR_BODY_COLORS.length;
  return CAR_BODY_COLORS[i];
}

export default function ParkingMap({
  apriltags,
  slots,
  highlightedSlotId,
  boundsOverride,
  svgRef,
  children,
  className,
}: Props) {
  // bounds 는 SVG 좌표계 기준 (y 는 world y 를 부호 반전한 값).
  // world y 양수가 위쪽이지만 SVG y 양수는 아래쪽이라 화면 표시 전 반전한다.
  const computedBounds = useMemo(() => computeBounds(apriltags), [apriltags]);

  // override 가 있으면 viewBox 를 강제. 미니맵·zoom/pan 등에서 사용.
  const bounds = boundsOverride ?? computedBounds;

  // apriltag id → 좌표 매핑 (슬롯 위치 찾을 때 사용)
  const apriltagById = useMemo(() => {
    const map = new Map<number, AprilTagItem>();
    for (const a of apriltags) map.set(a.id, a);
    return map;
  }, [apriltags]);

  return (
    <svg
      ref={svgRef}
      viewBox={`${bounds.minX} ${bounds.minY} ${bounds.width} ${bounds.height}`}
      className={className}
      preserveAspectRatio="xMidYMid meet"
    >
      {/* 아스팔트 바닥 — 항상 원본 computedBounds 영역에만 깔린다.
          (viewBox 가 zoom/pan 으로 바뀌어도 바닥 자체가 늘어나거나 따라오지 않도록
          bounds 가 아니라 computedBounds 로 그린다.) */}
      <rect
        x={computedBounds.minX}
        y={computedBounds.minY}
        width={computedBounds.width}
        height={computedBounds.height}
        className="fill-slate-800"
      />

      {/* zone 노드 (entry/exit/standby) */}
      {apriltags
        .filter((a) => a.zone && a.zone !== 'slot')
        .map((a) => (
          <g key={`zone-${a.id}`}>
            <rect
              x={a.pos_x - ZONE_W / 2}
              y={-a.pos_y - ZONE_H / 2}
              width={ZONE_W}
              height={ZONE_H}
              rx={0.06}
              className={`${ZONE_COLORS[a.zone as string] ?? 'fill-slate-600'} stroke-white/40`}
              strokeWidth={0.012}
            />
            <text
              x={a.pos_x}
              y={-a.pos_y + 0.05}
              textAnchor="middle"
              className="fill-white pointer-events-none font-semibold"
              style={{ fontSize: 0.15 }}
            >
              {a.zone}
            </text>
          </g>
        ))}

      {/* 슬롯 — 실제 주차장 도색선 + 점유 시 차량 SVG */}
      {slots.map((slot) => {
        if (slot.apriltag_id == null) return null;
        const tag = apriltagById.get(slot.apriltag_id);
        if (!tag) return null;
        const isHighlighted = highlightedSlotId === slot.slot_id;
        const cx = tag.pos_x;
        const cy = -tag.pos_y;
        const fillClass = isHighlighted
          ? 'fill-sky-400/30'
          : SLOT_STATUS_FILL[slot.status] ?? 'fill-transparent';
        const strokeClass = isHighlighted ? 'stroke-sky-300' : 'stroke-white/70';

        return (
          <g key={`slot-${slot.slot_id}`}>
            {/* 도색선 — 흰색 두꺼운 라인 */}
            <rect
              x={cx - SLOT_W / 2}
              y={cy - SLOT_H / 2}
              width={SLOT_W}
              height={SLOT_H}
              rx={0.02}
              className={`${fillClass} ${strokeClass}`}
              strokeWidth={0.022}
            />

            {/* 점유 시 차량 — slot_id 별 색 + 본체 + 앞/뒷유리 + 휠 + 사이드미러 */}
            {slot.status === 'occupied' && (
              <g pointerEvents="none">
                {(() => {
                  const body = pickCarColor(slot.slot_id);
                  // 윈도우 색은 다크 톤 고정 (선팅 느낌). 차체 색과 무관.
                  return (
                    <>
                      {/* 휠 — 4개. 본체 밖으로 살짝 노출되어 윤곽감 강조. */}
                      <rect x={cx - 0.2} y={cy - 0.26} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />
                      <rect x={cx + 0.16} y={cy - 0.26} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />
                      <rect x={cx - 0.2} y={cy + 0.16} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />
                      <rect x={cx + 0.16} y={cy + 0.16} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />

                      {/* 차 본체 */}
                      <rect
                        x={cx - 0.18}
                        y={cy - 0.32}
                        width={0.36}
                        height={0.64}
                        rx={0.1}
                        className={body}
                      />

                      {/* 사이드미러 — 본체 어깨선 (앞유리 옆) */}
                      <rect x={cx - 0.21} y={cy - 0.2} width={0.04} height={0.04} rx={0.012} className={body} />
                      <rect x={cx + 0.17} y={cy - 0.2} width={0.04} height={0.04} rx={0.012} className={body} />

                      {/* 앞유리 — 위쪽(전방), 다크 선팅 */}
                      <rect
                        x={cx - 0.13}
                        y={cy - 0.24}
                        width={0.26}
                        height={0.14}
                        rx={0.04}
                        className="fill-slate-900/70"
                      />
                      {/* 뒷유리 — 아래쪽(후방) */}
                      <rect
                        x={cx - 0.12}
                        y={cy + 0.08}
                        width={0.24}
                        height={0.1}
                        rx={0.03}
                        className="fill-slate-900/60"
                      />
                    </>
                  );
                })()}
              </g>
            )}

            {/* 슬롯 코드 — 비어있는 슬롯에만 표시 (점유 슬롯은 차량 위에 안 겹치게) */}
            {slot.status !== 'occupied' && (
              <text
                x={cx}
                y={cy + 0.05}
                textAnchor="middle"
                className="fill-white/80 pointer-events-none font-semibold"
                style={{ fontSize: 0.13 }}
              >
                {slot.slot_code}
              </text>
            )}
          </g>
        );
      })}

      {/* 자식 오버레이 (경로, 마커 등) */}
      {children?.(bounds)}
    </svg>
  );
}
