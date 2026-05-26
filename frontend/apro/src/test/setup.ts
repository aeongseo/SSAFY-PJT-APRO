// vitest 글로벌 setup (INFRA-282).
//
// jest-dom 의 toBeInTheDocument 등 매처를 자동 등록하고, 매 테스트마다 cleanup 한다.
// IntersectionObserver / ResizeObserver / matchMedia 등 jsdom 미지원 API 의 stub 도 여기에 둔다.

import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach, vi } from 'vitest';

// React Testing Library — 테스트 간 DOM 초기화.
afterEach(() => {
  cleanup();
});

// jsdom 이 구현하지 않는 브라우저 API stub.

// matchMedia — Tailwind 의 일부 유틸이 SSR-safe 가드 없이 호출하는 경우 대비.
if (typeof window !== 'undefined' && !window.matchMedia) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

// ResizeObserver — 일부 차트 / 맵 컴포넌트가 사용.
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}
if (typeof globalThis.ResizeObserver === 'undefined') {
  globalThis.ResizeObserver = ResizeObserverMock as unknown as typeof ResizeObserver;
}

// IntersectionObserver
class IntersectionObserverMock {
  root = null;
  rootMargin = '';
  thresholds: ReadonlyArray<number> = [];
  observe() {}
  unobserve() {}
  disconnect() {}
  takeRecords(): IntersectionObserverEntry[] { return []; }
}
if (typeof globalThis.IntersectionObserver === 'undefined') {
  globalThis.IntersectionObserver =
    IntersectionObserverMock as unknown as typeof IntersectionObserver;
}

// WebSocket — useWebSocket 훅 테스트 시 실 연결 없이 통과.
class WebSocketMock {
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  readyState = WebSocketMock.CONNECTING;
  onopen: ((this: WebSocket, ev: Event) => void) | null = null;
  onclose: ((this: WebSocket, ev: CloseEvent) => void) | null = null;
  onmessage: ((this: WebSocket, ev: MessageEvent) => void) | null = null;
  onerror: ((this: WebSocket, ev: Event) => void) | null = null;
  send = vi.fn();
  close = vi.fn();
  constructor(public url: string) {}
}
if (typeof globalThis.WebSocket === 'undefined') {
  globalThis.WebSocket = WebSocketMock as unknown as typeof WebSocket;
}
