// 키오스크용 차량 경로 조회 훅.
//
// 입차/출차 record id 와 desired destination 을 받아 해당 차량의 이동 경로를 반환한다.
//
// 흐름:
//   1. GET /parking/records/{id} → tasks 배열 받음
//   2. tasks 에서 task_type='move', destination=원하는 곳 (slot/exit) 찾기
//   3. GET /tasks/{task_id} → path 받음
//   4. path 없음/매치 실패 → null 반환 (잘못된 직선 폴백을 그려 사용자에게 오해 주는 대신 미표시)
//
// 폴백 직선 (entry↔slot, slot↔exit) 로직은 이전에 시도됐다가 운영자 피드백으로 제거됨
// — 실제 로봇 경로와 다른 직선이 잠깐 그려져 혼란 유발. 이제는 path 가 확보될 때까지
// 폴링하며 PathPolyline 자체를 그리지 않는다.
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
  /** 실제 BE path vs 폴백 여부 (현재 폴백 미사용 — 항상 false). */
  isFallback: boolean;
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
