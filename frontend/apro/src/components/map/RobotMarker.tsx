// 맵 위 로봇 마커.
//
// WebSocket 위치 메시지가 일정 간격(수십~수백 ms)으로 들어오므로
// SVG transform 에 CSS transition 을 걸어 부드럽게 보간 표시한다.
import type { RobotStatus } from '@/types/api';

interface Props {
  pos_x: number;
  pos_y: number;
  heading: number; // 라디안
  robotCode?: string;
  status?: RobotStatus | null;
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

export default function RobotMarker({ pos_x, pos_y, heading, robotCode, status }: Props) {
  const deg = (heading * 180) / Math.PI;
  const colorClass = status ? STATUS_COLOR[status] : 'fill-zinc-400';

  return (
    <g
      style={{
        transform: `translate(${pos_x}px, ${pos_y}px) rotate(${deg}deg)`,
        transformBox: 'fill-box',
        transformOrigin: 'center',
        transition: 'transform 300ms linear',
        // 로봇 마커 위에서 발생하는 클릭이 아래 슬롯 클릭 영역으로 전달되도록 한다.
        pointerEvents: 'none',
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
