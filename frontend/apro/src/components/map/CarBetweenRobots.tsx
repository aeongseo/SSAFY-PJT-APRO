// 페어 운반 시 두 로봇 사이에 그리는 차량 SVG.
//
// 차량의 위치 = 두 로봇 위치의 중점.
// 차량의 회전 = leader → follower 방향 (페어 로봇이 차량의 앞/뒤를 양쪽에서 리프팅하므로
//   차량 장축이 두 로봇을 잇는 선과 평행).
//
// 색은 record_id (또는 slot_id) 기반으로 deterministic — 슬롯에 주차된 차량과
// 시각적 연속성 유지를 위해 같은 팔레트 사용.

const CAR_BODY_COLORS = [
  'fill-slate-300',
  'fill-slate-100',
  'fill-slate-700',
  'fill-rose-700',
  'fill-sky-700',
];

function pickCarColor(key: number): string {
  return CAR_BODY_COLORS[Math.abs(key) % CAR_BODY_COLORS.length];
}

interface Props {
  leaderX: number;
  leaderY: number;
  followerX: number;
  followerY: number;
  /** 색상 deterministic 결정용 키 — record_id 또는 fallback */
  colorKey?: number;
}

export default function CarBetweenRobots({
  leaderX,
  leaderY,
  followerX,
  followerY,
  colorKey,
}: Props) {
  const midX = (leaderX + followerX) / 2;
  const midY = (leaderY + followerY) / 2;
  // world y 양수 = 화면 위쪽. SVG y 반전 적용.
  const dx = followerX - leaderX;
  const dy = -(followerY - leaderY);
  const rotDeg = (Math.atan2(dy, dx) * 180) / Math.PI;

  const body = pickCarColor(colorKey ?? 0);

  return (
    <g
      transform={`translate(${midX} ${-midY}) rotate(${rotDeg})`}
      pointerEvents="none"
      style={{ transition: 'transform 300ms linear' }}
    >
      {/* 차량 — 장축이 x축(leader→follower 방향). 표준 차량 사이즈 0.7 × 0.4m. */}
      {/* 휠 4개 — 본체 외곽 살짝 노출. */}
      <rect x={-0.27} y={-0.22} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />
      <rect x={0.23} y={-0.22} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />
      <rect x={-0.27} y={0.12} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />
      <rect x={0.23} y={0.12} width={0.04} height={0.1} rx={0.015} className="fill-slate-900" />

      {/* 차 본체 */}
      <rect x={-0.32} y={-0.18} width={0.64} height={0.36} rx={0.1} className={body} />

      {/* 사이드미러 (어깨선) */}
      <rect x={-0.20} y={-0.21} width={0.04} height={0.04} rx={0.012} className={body} />
      <rect x={0.16} y={-0.21} width={0.04} height={0.04} rx={0.012} className={body} />

      {/* 앞유리 (전방 = local +x) */}
      <rect x={0.05} y={-0.13} width={0.20} height={0.26} rx={0.04} className="fill-slate-900/70" />
      {/* 뒷유리 */}
      <rect x={-0.25} y={-0.10} width={0.15} height={0.20} rx={0.03} className="fill-slate-900/60" />
    </g>
  );
}
