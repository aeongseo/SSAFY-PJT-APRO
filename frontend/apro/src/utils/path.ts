// 경로(polyline) 와 한 점을 받아 "지나간 부분" / "남은 부분" 으로 분할한다.
//
// 알고리즘:
//   1. 각 세그먼트 [path[i], path[i+1]] 에 점 P 를 투영해 직각 거리 계산
//   2. 가장 가까운 세그먼트를 찾음
//   3. 투영점에서 분할 — 이전 + 투영점 = traveled / 투영점 + 이후 = upcoming
import type { TaskPathPoint } from '@/types/api';

export interface SplitPathResult {
  traveled: TaskPathPoint[];
  upcoming: TaskPathPoint[];
  /** 현재 점에서 가장 가까운 경로상 점까지의 거리(미터). 추적 이탈 감지에 사용 가능. */
  closestDistance: number;
}

export function splitPathAtPoint(
  path: TaskPathPoint[],
  pos: { pos_x: number; pos_y: number },
): SplitPathResult {
  if (path.length < 2) {
    return { traveled: [], upcoming: [...path], closestDistance: 0 };
  }

  let bestSeg = 0;
  let bestT = 0;
  let bestDistSq = Infinity;
  let bestProj: TaskPathPoint = { pos_x: path[0].pos_x, pos_y: path[0].pos_y };

  for (let i = 0; i < path.length - 1; i++) {
    const a = path[i];
    const b = path[i + 1];
    const ax = b.pos_x - a.pos_x;
    const ay = b.pos_y - a.pos_y;
    const len2 = ax * ax + ay * ay;
    if (len2 === 0) continue;

    const apx = pos.pos_x - a.pos_x;
    const apy = pos.pos_y - a.pos_y;
    const t = Math.max(0, Math.min(1, (apx * ax + apy * ay) / len2));
    const px = a.pos_x + ax * t;
    const py = a.pos_y + ay * t;
    const dx = pos.pos_x - px;
    const dy = pos.pos_y - py;
    const distSq = dx * dx + dy * dy;

    if (distSq < bestDistSq) {
      bestDistSq = distSq;
      bestSeg = i;
      bestT = t;
      bestProj = { pos_x: px, pos_y: py };
    }
  }

  // 분할: path[0..bestSeg] + 투영점 = traveled / 투영점 + path[bestSeg+1..end] = upcoming
  const traveled: TaskPathPoint[] = [...path.slice(0, bestSeg + 1), bestProj];
  const upcoming: TaskPathPoint[] = [bestProj, ...path.slice(bestSeg + 1)];

  // 투영점이 세그먼트 끝점과 일치하는 경우 중복 좌표가 생기므로 제거한다.
  // bestT === 0: 투영점이 path[bestSeg] 와 같음 → traveled 의 마지막 두 점이 중복
  // bestT === 1: 투영점이 path[bestSeg+1] 과 같음 → upcoming 의 첫 두 점이 중복
  if (bestT === 0 && traveled.length >= 2) {
    traveled.pop();
  }
  if (bestT === 1 && upcoming.length >= 2) {
    upcoming.shift();
  }

  return {
    traveled,
    upcoming,
    closestDistance: Math.sqrt(bestDistSq),
  };
}
