import type { TaskPathPoint } from '@/types/api';

interface Props {
  path: TaskPathPoint[];
  className?: string;
}

/** 경로 좌표를 SVG polyline 으로 그린다. */
export default function PathPolyline({ path, className }: Props) {
  if (path.length < 2) return null;
  // SVG y 축 반전 — world y 를 그대로 쓰면 위아래가 뒤집힘.
  const points = path.map((p) => `${p.pos_x},${-p.pos_y}`).join(' ');
  return (
    <polyline
      points={points}
      fill="none"
      strokeWidth={0.08}
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeDasharray="0.3 0.15"
      className={className ?? 'stroke-sky-400'}
    />
  );
}
