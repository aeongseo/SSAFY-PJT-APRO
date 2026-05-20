// 로봇별 마지막 통신 시각 글로벌 스토어.
//
// useRobotLocation / useRobotStatus 가 WS 메시지를 받을 때마다 recordHeartbeat(id) 호출 →
// 모든 useRobotHeartbeat(id) consumer 가 최신 timestamp 를 읽을 수 있다.
//
// 별도 WS 연결을 만들지 않고 기존 위치·상태 메시지를 heartbeat proxy 로 활용한다.
// BE 가 명시적 heartbeat 채널을 제공하면 여기서 교체.
import { useEffect, useState } from 'react';

const HEARTBEAT_TIMEOUT_MS = 30_000;
const TICK_MS = 5_000;

const heartbeatMap = new Map<number, number>();
const listeners = new Set<() => void>();

function notify() {
  listeners.forEach((l) => l());
}

/** WS 메시지 수신 시 호출 — 해당 로봇의 마지막 통신 시각 갱신. */
export function recordHeartbeat(robotId: number): void {
  heartbeatMap.set(robotId, Date.now());
  notify();
}

export interface HeartbeatState {
  /** null 이면 한 번도 메시지를 받은 적이 없는 상태. */
  lastSeenAt: Date | null;
  /** 30초 이내 메시지가 있었으면 true. */
  isOnline: boolean;
  /** 마지막 메시지 이후 경과 시간 (초). null = 아직 한 번도 없음. */
  secondsSinceLast: number | null;
}

export function useRobotHeartbeat(robotId: number | null | undefined): HeartbeatState {
  // 스토어 변경 시 리렌더 트리거용 dummy state.
  const [, force] = useState({});
  // isOnline 판정을 위해 주기적으로 now 도 다시 계산해야 한다 (메시지 없이도 시간 흐름 반영).
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const handler = () => force({});
    listeners.add(handler);
    const tick = setInterval(() => setNow(Date.now()), TICK_MS);
    return () => {
      listeners.delete(handler);
      clearInterval(tick);
    };
  }, []);

  if (robotId == null) {
    return { lastSeenAt: null, isOnline: false, secondsSinceLast: null };
  }
  const ts = heartbeatMap.get(robotId);
  if (ts == null) {
    return { lastSeenAt: null, isOnline: false, secondsSinceLast: null };
  }
  const elapsed = now - ts;
  return {
    lastSeenAt: new Date(ts),
    isOnline: elapsed < HEARTBEAT_TIMEOUT_MS,
    secondsSinceLast: Math.floor(elapsed / 1000),
  };
}
