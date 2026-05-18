// 슬롯 맵에서 로봇 클릭 시 표시되는 팝오버.
//
// SVG <foreignObject> 안에 일반 HTML 카드를 띄워, 로봇 위치(pos_x, pos_y)에
// 부착된 채로 함께 이동한다. WS 위치 갱신 시 부모(PairLayer)가 새 좌표로
// 리렌더하면 팝오버도 따라간다.
//
// 좌표 단위 트릭: SVG viewBox 가 m 단위로 매우 작아서(시연맵 ~3×2m),
// foreignObject 안에서 일반 CSS px(14px 폰트 등) 을 그대로 쓰면 SVG 전체를
// 뒤덮어버린다. 그래서 <g transform> 으로 1/SCALE 만큼 축소 적용한 뒤
// foreignObject 는 충분히 큰 px 크기(예: 240×170) 로 잡는다. 결과적으로
// HTML 내부는 일반 px 사이즈로 작성 가능.
import { X } from 'lucide-react';
import type { MouseEvent } from 'react';

interface MapBounds {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
}

interface Props {
  pos_x: number;
  pos_y: number;
  robotCode: string;
  statusLabel: string;
  /** Tailwind text color class — 상태별 색 강조 */
  statusColor: string;
  /** task 가 없으면 null */
  taskId: number | null;
  /** 라디안 — 표시는 도(deg) 로 변환 */
  heading: number;
  /** ParkingMap 의 viewBox 경계. 팝오버가 밖으로 넘치면 반대편으로 뒤집기 위해 사용. */
  bounds: MapBounds;
  onClose: () => void;
  onDetail: () => void;
}

// foreignObject 내부 가상 픽셀 사이즈. 일반 CSS 처럼 작성하도록 충분히 크게.
const POPOVER_W_PX = 200;
const POPOVER_H_PX = 150;
// 1 SVG world unit (=1m) 에 대응시킬 픽셀. 이 값을 키우면 팝오버가 작아진다.
// 110 기준 박스 사이즈 약 1.82×1.36m. 내부 폰트는 아래에서 한 단계씩 키워 슬롯 라벨에 맞춘다.
const PX_PER_M = 110;
// 마커(0.3m) 우상단 옵셋 — SVG world 단위.
const OFFSET_X_M = 0.2;
const OFFSET_Y_M = 0.2;

export default function RobotPopover({
  pos_x,
  pos_y,
  robotCode,
  statusLabel,
  statusColor,
  taskId,
  heading,
  bounds,
  onClose,
  onDetail,
}: Props) {
  // 팝오버 월드 좌표 크기 (m).
  const popW = POPOVER_W_PX / PX_PER_M;
  const popH = POPOVER_H_PX / PX_PER_M;

  // 기본 배치: 마커 우상단. 공간이 모자라면 반대편으로 뒤집어 viewBox 안에 들어오게 한다.
  // - 오른쪽 공간 부족 → 왼쪽으로
  // - 위쪽 공간 부족 → 아래쪽으로
  const wantRightX = pos_x + OFFSET_X_M;
  const placeLeft = wantRightX + popW > bounds.maxX;
  const tx = placeLeft ? pos_x - OFFSET_X_M - popW : wantRightX;

  // SVG y 축은 반전. world y 양수 = SVG y 음수.
  // 위쪽 배치(SVG 기준 위 = 더 작은 y): screenY_top = -pos_y - OFFSET - popH
  // 아래쪽 배치: screenY_bottom = -pos_y + OFFSET
  const wantTopY = -pos_y - OFFSET_Y_M - popH;
  const placeBelow = wantTopY < bounds.minY;
  const ty = placeBelow ? -pos_y + OFFSET_Y_M : wantTopY;

  const scale = 1 / PX_PER_M;
  const headingDeg = ((heading * 180) / Math.PI).toFixed(0);

  const stop = (e: MouseEvent) => e.stopPropagation();

  return (
    <g transform={`translate(${tx} ${ty}) scale(${scale})`}>
      <foreignObject
        x={0}
        y={0}
        width={POPOVER_W_PX}
        height={POPOVER_H_PX}
        style={{ overflow: 'visible' }}
      >
        <div
          xmlns="http://www.w3.org/1999/xhtml"
          onClick={stop}
          className="relative bg-zinc-900/95 backdrop-blur-sm border border-zinc-700 rounded-lg shadow-xl text-white p-3 text-sm leading-relaxed"
          style={{ pointerEvents: 'auto' }}
        >
          {/* 헤더 */}
          <div className="flex items-center justify-between mb-2">
            <span className="font-bold text-base text-white truncate">{robotCode}</span>
            <button
              type="button"
              onClick={onClose}
              className="text-zinc-400 hover:text-white shrink-0 p-0.5 -m-0.5"
              aria-label="닫기"
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          {/* 상태 */}
          <div className="flex items-baseline gap-2 mb-1">
            <span className="text-zinc-500 w-10 shrink-0">상태</span>
            <span className={`font-semibold ${statusColor}`}>{statusLabel}</span>
          </div>

          {/* Task */}
          <div className="flex items-baseline gap-2 mb-1">
            <span className="text-zinc-500 w-10 shrink-0">작업</span>
            {taskId != null ? (
              <span className="text-zinc-200 tabular-nums">#{taskId}</span>
            ) : (
              <span className="text-zinc-600">없음</span>
            )}
          </div>

          {/* 위치 */}
          <div className="flex items-baseline gap-2 mb-3">
            <span className="text-zinc-500 w-10 shrink-0">위치</span>
            <span className="text-zinc-200 tabular-nums">
              ({pos_x.toFixed(2)}, {pos_y.toFixed(2)}) · {headingDeg}°
            </span>
          </div>

          {/* 상세 페이지 버튼 */}
          <button
            type="button"
            onClick={onDetail}
            className="w-full bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 hover:text-sky-200 rounded py-1.5 px-2 font-medium transition-colors text-sm"
          >
            상세 페이지 →
          </button>
        </div>
      </foreignObject>
    </g>
  );
}
