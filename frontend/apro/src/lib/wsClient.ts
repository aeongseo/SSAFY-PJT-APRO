// WebSocket URL 빌더.
//
// 모든 WS 엔드포인트는 /api/v1/ws/* 프리픽스 하에 통일돼 있다 (BE-262).
// 호출자는 /ws/... 또는 더 짧은 경로를 넘기고, 빌더가 /api/v1 을 자동으로 붙인다.
//
// dev: Vite proxy 가 /api/* 를 백엔드로 포워딩.
// prod: VITE_WS_BASE_URL (예: wss://example.com) 사용.

const WS_BASE = import.meta.env.VITE_WS_BASE_URL || '';
const API_PREFIX = '/api/v1';

/** 호출자 제공 경로(/ws/...)에 /api/v1 을 자동 prefix 한 전체 WebSocket URL 을 만든다. */
export function wsUrl(path: string): string {
  const fullPath = `${API_PREFIX}${path}`;
  if (WS_BASE) {
    return `${WS_BASE}${fullPath}`;
  }
  // 환경변수 없으면 Vite proxy 가용 — window.location 기반으로 동일 origin 사용
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${window.location.host}${fullPath}`;
}
