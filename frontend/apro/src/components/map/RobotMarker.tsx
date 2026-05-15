// 맵 위 로봇 마커.
//
// WebSocket 위치 메시지가 일정 간격(수십~수백 ms)으로 들어오므로
// SVG transform 에 CSS transition 을 걸어 부드럽게 보간 표시한다.
//
// onClick prop 이 주어지면 마커가 클릭 가능 (커서 변경 + 이벤트 전달).
// 미지정 시 pointer-events: none 으로 슬롯 클릭에 영향을 주지 않는다.
import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import type { RobotStatus } from '@/types/api';

interface Props {
  pos_x: number;
  pos_y: number;
  heading: number; // 라디안
  robotCode?: string;
  status?: RobotStatus | null;
  onClick?: () => void;
}

export default function RobotMarker({
  pos_x,
  pos_y,
  heading,
  robotCode,
  status,
  onClick,
}: Props) {
  // SVG y 축은 아래쪽 양수, world y 는 위쪽 양수 → translate y 와 회전각 모두 부호 반전.
  const deg = -(heading * 180) / Math.PI;
  const colorClass = status ? ROBOT_STATUS_META[status].fill : 'fill-zinc-400';
  const clickable = onClick != null;

  return (
    <g
      onClick={onClick}
      transform={`translate(${pos_x} ${-pos_y}) rotate(${deg})`}
      style={{
        transition: 'transform 300ms linear',
        // 클릭 핸들러가 없으면 슬롯 클릭이 통과되도록 pointer-events 차단.
        // 클릭 가능한 경우 cursor 도 함께 표시.
        pointerEvents: clickable ? 'auto' : 'none',
        cursor: clickable ? 'pointer' : undefined,
      }}
    >
      {/* 본체 — 실 로봇 외형 0.3m × 0.3m 사각형 (m 단위) */}
      <rect
        x={-0.15}
        y={-0.15}
        width={0.3}
        height={0.3}
        rx={0.04}
        className={`${colorClass} stroke-white`}
        strokeWidth={0.025}
      />
      {/* 진행 방향 화살표 — 본체 앞 가장자리(x=0.15)에서 0.25 까지 */}
      <polygon points="0.15,-0.07 0.25,0 0.15,0.07" className="fill-white" />
      {/* 식별자 라벨 */}
      {robotCode && (
        <text
          y={-0.25}
          textAnchor="middle"
          className="fill-white pointer-events-none"
          style={{ fontSize: 0.13 }}
        >
          {robotCode}
        </text>
      )}
    </g>
  );
}
