// 경로를 따라 이동하는 차량 마커.
//
// 주어진 경로(좌표 배열)를 따라 requestAnimationFrame 으로 보간 이동한다.
// 끝점 도달 후 onComplete 콜백 호출.
import { useEffect, useRef, useState } from 'react';

import type { TaskPathPoint } from '@/types/api';

interface Props {
  path: TaskPathPoint[];
  /** 전체 경로 이동에 걸리는 시간(ms). */
  durationMs?: number;
  onComplete?: () => void;
}

interface Pose {
  x: number;
  y: number;
  /** 라디안. 진행 방향 회전용. */
  heading: number;
}

export default function CarMarker({ path, durationMs = 8000, onComplete }: Props) {
  const [pose, setPose] = useState<Pose | null>(null);
  // onComplete 의 최신 참조 — 의존성 배열에 넣지 않아도 latest 가 보이게.
  // render 중 ref.current 변경은 룰 위반이라 useEffect 로 감싼다.
  const onCompleteRef = useRef(onComplete);
  useEffect(() => {
    onCompleteRef.current = onComplete;
  });

  // path 를 따라 requestAnimationFrame 으로 pose 를 보간 갱신한다.
  // setPose 가 tick 마다 호출되지만 외부 source (시간 흐름) 를 React 내부 상태로
  // 동기화하는 의도된 애니메이션 루프라 react-hooks/set-state-in-effect 는 블록 단위 비활성화.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (path.length < 2) {
      setPose(path.length === 1 ? { x: path[0].pos_x, y: path[0].pos_y, heading: 0 } : null);
      return;
    }

    // 누적 거리 미리 계산해 t∈[0,1]을 따라 보간한다.
    const segments: { from: TaskPathPoint; to: TaskPathPoint; len: number; acc: number }[] = [];
    let total = 0;
    for (let i = 0; i < path.length - 1; i++) {
      const from = path[i];
      const to = path[i + 1];
      const dx = to.pos_x - from.pos_x;
      const dy = to.pos_y - from.pos_y;
      const len = Math.hypot(dx, dy);
      segments.push({ from, to, len, acc: total });
      total += len;
    }
    if (total === 0) {
      setPose({ x: path[0].pos_x, y: path[0].pos_y, heading: 0 });
      return;
    }

    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const targetDist = t * total;
      const seg = segments.find((s) => targetDist <= s.acc + s.len) ?? segments[segments.length - 1];
      const local = (targetDist - seg.acc) / seg.len;
      const x = seg.from.pos_x + (seg.to.pos_x - seg.from.pos_x) * local;
      const y = seg.from.pos_y + (seg.to.pos_y - seg.from.pos_y) * local;
      const heading = Math.atan2(seg.to.pos_y - seg.from.pos_y, seg.to.pos_x - seg.from.pos_x);
      setPose({ x, y, heading });

      if (t < 1) {
        raf = requestAnimationFrame(tick);
      } else {
        onCompleteRef.current?.();
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [path, durationMs]);
  /* eslint-enable react-hooks/set-state-in-effect */

  if (!pose) return null;
  // SVG y 축 반전 보정 — pos_y 와 회전각 모두 부호 반전.
  const deg = -(pose.heading * 180) / Math.PI;
  return (
    <g transform={`translate(${pose.x} ${-pose.y}) rotate(${deg})`}>
      <rect
        x={-0.4}
        y={-0.25}
        width={0.8}
        height={0.5}
        rx={0.1}
        className="fill-sky-300 stroke-sky-100"
        strokeWidth={0.04}
      />
      {/* 진행 방향 표시 (앞 부분) */}
      <polygon points="0.3,-0.15 0.45,0 0.3,0.15" className="fill-white" />
    </g>
  );
}
