// 경로 폴리라인 오버레이.
//
// 175: 경로 선분 오버레이 — 주어진 path 를 polyline 으로 표시
// 176: 진행·완료 엣지 렌더링 — 현재 위치 기준으로 traveled(흐릿) / upcoming(밝게) 분할
//
// 부모(RobotLayer 등)가 path 와 location 을 prop 으로 내려보낸다.
// 이 컴포넌트는 WS 구독을 하지 않는 순수 컴포넌트.
// pointer-events: none — 슬롯 클릭을 가로채지 않도록.
import { useMemo } from 'react';

import PathPolyline from '@/components/map/PathPolyline';
import type { TaskPathPoint } from '@/types/api';
import { splitPathAtPoint } from '@/utils/path';

interface Props {
  path: TaskPathPoint[] | null;
  location: { pos_x: number; pos_y: number } | null;
}

export default function RobotPathOverlay({ path, location }: Props) {
  const split = useMemo(() => {
    if (!path || path.length < 2) return null;
    if (!location) {
      // 위치 미수신: 전체를 upcoming 으로 표시
      return { traveled: [], upcoming: path, closestDistance: 0 };
    }
    return splitPathAtPoint(path, {
      pos_x: location.pos_x,
      pos_y: location.pos_y,
    });
  }, [path, location]);

  if (!split) return null;

  return (
    <g style={{ pointerEvents: 'none' }}>
      {split.traveled.length >= 2 && (
        <PathPolyline path={split.traveled} className="stroke-slate-500/40" />
      )}
      {split.upcoming.length >= 2 && (
        <PathPolyline path={split.upcoming} className="stroke-sky-400/80" />
      )}
    </g>
  );
}
