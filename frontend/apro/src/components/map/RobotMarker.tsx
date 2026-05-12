// 맵 위 로봇 마커.
//
// WebSocket 위치 메시지가 일정 간격(수십~수백 ms)으로 들어오므로
// SVG transform 에 CSS transition 을 걸어 부드럽게 보간 표시한다.
//
// onClick prop 이 주어지면 마커가 클릭 가능 (커서 변경 + 이벤트 전달).
// 미지정 시 pointer-events: none 으로 슬롯 클릭에 영향을 주지 않는다.
import type { RobotStatus } from '@/types/api';

interface Props {
  pos_x: number;
  pos_y: number;
  heading: number; // 라디안
  robotCode?: string;
  status?: RobotStatus | null;
  onClick?: () => void;
}

const STATUS_COLOR: Record<RobotStatus, string> = {
  idle: 'fill-zinc-400',
  moving: 'fill-sky-400',
  moving_done: 'fill-sky-300',
  lifting: 'fill-amber-400',
  lifting_done: 'fill-amber-300',
  lowering: 'fill-amber-400',
  lowering_done: 'fill-amber-300',
  estop: 'fill-rose-500',
  offline: 'fill-zinc-600',
};

export default function RobotMarker({
  pos_x,
  pos_y,
  heading,
  robotCode,
  status,
  onClick,
}: Props) {
  const deg = (heading * 180) / Math.PI;
  const colorClass = status ? STATUS_COLOR[status] : 'fill-zinc-400';
  const clickable = onClick != null;

  return (
    <g
      onClick={onClick}
      style={{
        transform: `translate(${pos_x}px, ${pos_y}px) rotate(${deg}deg)`,
        transformBox: 'fill-box',
        transformOrigin: 'center',
        transition: 'transform 300ms linear',
        // 클릭 핸들러가 없으면 슬롯 클릭이 통과되도록 pointer-events 차단.
        // 클릭 가능한 경우 cursor 도 함께 표시.
        pointerEvents: clickable ? 'auto' : 'none',
        cursor: clickable ? 'pointer' : undefined,
      }}
    >
      {/* 본체 */}
      <circle r={0.35} className={`${colorClass} stroke-white`} strokeWidth={0.05} />
      {/* 진행 방향 화살표 */}
      <polygon points="0.2,-0.15 0.4,0 0.2,0.15" className="fill-white" />
      {/* 식별자 라벨 */}
      {robotCode && (
        <text
          y={-0.55}
          textAnchor="middle"
          className="fill-white pointer-events-none"
          style={{ fontSize: 0.25 }}
        >
          {robotCode}
        </text>
      )}
    </g>
  );
}
