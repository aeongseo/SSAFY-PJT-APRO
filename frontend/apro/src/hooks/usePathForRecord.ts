// 키오스크용 차량 경로 조회 훅.
//
// 입차/출차 record id 와 desired destination 을 받아 해당 차량의 이동 경로를 반환한다.
//
// 흐름:
//   1. GET /parking/records/{id} → tasks 배열 받음
//   2. tasks 에서 task_type='move', destination=원하는 곳 (slot/exit) 찾기
//   3. GET /tasks/{task_id} → path 받음  (예영 BE — 미구현 가능성 있음)
//   4. 실패 시: AprilTag 좌표로 entry/slot/exit 두 점 잇는 직선 폴백
import { useEffect, useState } from 'react';

import { useApriltags } from '@/api/apriltag';
import { useRecord } from '@/api/record';
import { useSlots } from '@/api/slot';
import { getTaskDetail } from '@/api/task';
import type { TaskPathPoint } from '@/types/api';

type Destination = 'slot' | 'exit';

interface UsePathResult {
  path: TaskPathPoint[] | null;
  isLoading: boolean;
  /** 실제 BE path vs 폴백 여부 */
  isFallback: boolean;
}

function findFallbackPath(
  destination: Destination,
  slotApriltagId: number | null,
  apriltagById: Map<number, { pos_x: number; pos_y: number; zone: string | null }>,
): TaskPathPoint[] | null {
  // zone 'entry' / 'exit' 노드 좌표를 찾는다 (대표 1개).
  const findZone = (zone: string) => {
    for (const tag of apriltagById.values()) {
      if (tag.zone === zone) return tag;
    }
    return null;
  };
  const entry = findZone('entry');
  const exit = findZone('exit');
  const slot = slotApriltagId != null ? apriltagById.get(slotApriltagId) : null;

  if (destination === 'slot' && entry && slot) {
    return [
      { pos_x: entry.pos_x, pos_y: entry.pos_y },
      { pos_x: slot.pos_x, pos_y: slot.pos_y },
    ];
  }
  if (destination === 'exit' && slot && exit) {
    return [
      { pos_x: slot.pos_x, pos_y: slot.pos_y },
      { pos_x: exit.pos_x, pos_y: exit.pos_y },
    ];
  }
  return null;
}

export function usePathForRecord(
  recordId: number | null | undefined,
  destination: Destination,
): UsePathResult {
  // dispatcher 는 1초 tick 으로 큐를 비우며 RobotTask 를 만든다. 키오스크가 record
  // 받은 직후엔 tasks 가 비어 있을 수 있어, destination 매치 move task 가 채워질
  // 때까지 1초마다 record 를 refetch 한다. 매치되는 task 가 보이면 폴링 중단.
  const [pollNeeded, setPollNeeded] = useState(true);
  const recordQuery = useRecord(recordId, {
    refetchInterval: pollNeeded ? 1000 : false,
  });
  const apriltagsQuery = useApriltags();
  const slotsQuery = useSlots();

  const [path, setPath] = useState<TaskPathPoint[] | null>(null);
  const [isFallback, setIsFallback] = useState(false);
  const [taskLoading, setTaskLoading] = useState(false);

  // recordQuery / apriltagsQuery / slotsQuery 의 데이터 도착에 따라 path 를 재계산한다.
  // 외부 비동기 source(react-query 데이터, BE 응답) 를 React 내부 상태로 동기화하는
  // 정당한 패턴이라 react-hooks/set-state-in-effect 는 블록 단위 비활성화.
  /* eslint-disable react-hooks/set-state-in-effect */
  useEffect(() => {
    if (!recordQuery.data || !apriltagsQuery.data || !slotsQuery.data) {
      setPath(null);
      return;
    }

    // apriltag id → meta map
    const apriltagById = new Map<number, { pos_x: number; pos_y: number; zone: string | null }>();
    for (const t of apriltagsQuery.data.items) {
      apriltagById.set(t.id, { pos_x: t.pos_x, pos_y: t.pos_y, zone: t.zone });
    }

    // 슬롯의 apriltag_id 찾기
    const slot = slotsQuery.data.items.find((s) => s.slot_id === recordQuery.data!.slot_id);
    const slotApriltagId = slot?.apriltag_id ?? null;

    // tasks 중 move + destination 매치 찾기.
    // 입차: tasks = [move→entry, lift, move→slot, lower] → destination='slot' 매치 = 두 번째 move
    // 출차: tasks = [move→slot, lift, move→exit, lower] → destination='exit' 매치 = 두 번째 move
    // 이렇게 잡아야 실제 로봇이 그래프 경로를 따라 그리는 path 와 일치한다.
    // (이전에는 destination 무시 + 첫 move 만 잡아서 BE 응답이 entry/slot 가는 path 가
    // 들어와도 destination 매치 실패로 항상 폴백 직선이 그려졌다.)
    const moveTask = recordQuery.data.tasks.find(
      (t) => t.task_type === 'move' && t.destination === destination,
    );

    if (!moveTask) {
      // 아직 dispatcher 가 RobotTask 를 만들기 전. 결정된 경로가 없으면 직선 폴백
      // 으로 잘못된 정보를 보여주는 대신 path 를 비워 PathPolyline 자체를 그리지
      // 않는다. 폴링이 계속 돌아 곧 채워진다.
      setPath(null);
      setIsFallback(false);
      return;
    }

    // destination 매치 move task 확보 — 더 이상 record 폴링 불필요.
    setPollNeeded(false);

    // 실제 BE path 시도
    setTaskLoading(true);
    let cancelled = false;
    getTaskDetail(moveTask.task_id)
      .then((task) => {
        if (cancelled) return;
        if (task.destination !== destination || !task.path || task.path.length < 2) {
          // path 가 아직 채워지지 않았거나 destination 불일치 — 폴백 직선 대신 미표시.
          setPath(null);
          setIsFallback(false);
        } else {
          setPath(task.path);
          setIsFallback(false);
        }
      })
      .catch(() => {
        if (cancelled) return;
        // BE 일시 실패. 잘못된 직선을 그리는 대신 path 미표시.
        setPath(null);
        setIsFallback(false);
      })
      .finally(() => {
        if (!cancelled) setTaskLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [recordQuery.data, apriltagsQuery.data, slotsQuery.data, destination]);
  /* eslint-enable react-hooks/set-state-in-effect */

  return {
    path,
    isLoading: recordQuery.isLoading || apriltagsQuery.isLoading || slotsQuery.isLoading || taskLoading,
    isFallback,
  };
}
