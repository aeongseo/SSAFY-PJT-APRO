// 두 로봇 사이에 표시되는 차량 박스.
//
// 페어가 차량을 들고 있을 때만 렌더링한다. 두 로봇 위치 중점에서 회전하는
// 직사각형으로 차량을 표현. 추후 polish 단계에서 차량 실루엣으로 교체 검토.
//
// pointer-events: none — 슬롯 클릭을 가로채지 않도록.

interface Point {
  pos_x: number;
  pos_y: number;
}

interface Props {
  /** 페어의 한 로봇 위치 */
  a: Point;
  /** 페어의 다른 로봇 위치 */
  b: Point;
  /** 박스 짧은 변(차량 폭, m). 기본 1.2m. */
  width?: number;
}

export default function VehicleBox({ a, b, width = 1.2 }: Props) {
  const cx = (a.pos_x + b.pos_x) / 2;
  const cy = (a.pos_y + b.pos_y) / 2;
  const dx = b.pos_x - a.pos_x;
  const dy = b.pos_y - a.pos_y;
  const length = Math.hypot(dx, dy);
  if (length === 0) return null;

  // SVG y 축 반전 보정 — translate y, 회전각 (dy 부호 반전) 모두 처리.
  const angleDeg = (Math.atan2(-dy, dx) * 180) / Math.PI;

  // 박스 길이는 두 로봇 거리에 약간의 여유(0.3m)를 더한 값.
  const boxLength = length + 0.3;

  return (
    <g
      style={{ pointerEvents: 'none' }}
      transform={`translate(${cx} ${-cy}) rotate(${angleDeg})`}
    >
      <rect
        x={-boxLength / 2}
        y={-width / 2}
        width={boxLength}
        height={width}
        rx={0.15}
        className="fill-amber-400/30 stroke-amber-300"
        strokeWidth={0.06}
      />
      {/* 진행 방향(앞쪽) 강조 */}
      <line
        x1={boxLength / 2}
        y1={-width / 2}
        x2={boxLength / 2}
        y2={width / 2}
        className="stroke-amber-200"
        strokeWidth={0.1}
      />
    </g>
  );
}
