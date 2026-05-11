// WebSocket URL 빌더.
//
// dev: Vite proxy가 /ws/* 를 백엔드로 포워딩하므로 상대 경로 사용 가능.
// prod: VITE_WS_BASE_URL (예: wss://example.com) 사용.
//
// 실제 연결/재연결 로직은 Phase 3 에서 useWebSocket 훅으로 구현한다.

const WS_BASE = import.meta.env.VITE_WS_BASE_URL || '';

/** /ws/... 경로를 받아 전체 WebSocket URL을 만든다. */
export function wsUrl(path: string): string {
  if (WS_BASE) {
    return `${WS_BASE}${path}`;
  }
  // 환경변수 없으면 Vite proxy 가용 — window.location 기반으로 동일 origin 사용
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}${path}`;
}
