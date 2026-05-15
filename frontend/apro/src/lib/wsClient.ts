// WebSocket URL 빌더.
//
// 모든 WS 엔드포인트는 /api/v1/ws/* 프리픽스 하에 통일돼 있다 (BE-262).
// 호출자는 /ws/... 또는 더 짧은 경로를 넘기고, 빌더가 /api/v1 을 자동으로 붙인다.
//
// 인증 (INFRA-292): 브라우저 WS API 는 Authorization 헤더를 보낼 수 없어
// localStorage 의 어드민 JWT 를 query 파라미터(?token=...) 로 첨부한다.
// 토큰이 없으면 BE 가 code 4401 로 핸드셰이크 거절 → useWebSocket 가 인증
// 페이지로 redirect.
//
// dev: Vite proxy 가 /api/* 를 백엔드로 포워딩.
// prod: VITE_WS_BASE_URL (예: wss://example.com) 사용.

import { getToken } from '@/hooks/useAuth';

const WS_BASE = import.meta.env.VITE_WS_BASE_URL || '';
const API_PREFIX = '/api/v1';

/** 호출자 제공 경로(/ws/...)에 /api/v1 + ?token=... 을 자동 첨부한 전체 WebSocket URL 을 만든다. */
export function wsUrl(path: string): string {
  const fullPath = `${API_PREFIX}${path}`;
  const base = WS_BASE
    ? `${WS_BASE}${fullPath}`
    : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}${fullPath}`;

  const token = getToken();
  if (!token) {
    // 토큰 없으면 BE 가 거절. 호출 자체는 막지 않음 — 401 흐름을 useWebSocket 이 인지.
    return base;
  }
  const separator = base.includes('?') ? '&' : '?';
  return `${base}${separator}token=${encodeURIComponent(token)}`;
}
