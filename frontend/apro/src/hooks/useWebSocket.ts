// 범용 WebSocket 훅.
//
// 자동 재연결 (지수 백오프, 최대 30초), 컴포넌트 unmount 시 자동 정리.
// JSON 메시지를 받아 onMessage 콜백으로 전달한다.
//
// 사용 예:
//   useWebSocket(url, {
//     onMessage: (msg) => { ... },
//     enabled: !!robotId,
//   });
import { useEffect, useRef } from 'react';

import { wsUrl } from '@/lib/wsClient';

interface Options<T> {
  /** url 이 nullish 거나 enabled=false 면 연결하지 않는다. */
  enabled?: boolean;
  onMessage?: (data: T) => void;
  onOpen?: () => void;
  onClose?: () => void;
  /** BE 가 인증 거절(4401/4403) 로 닫은 경우 호출. 재시도는 자동 중단된다. */
  onAuthFailure?: (code: number) => void;
}

// BE 가 명시적으로 거절한 close code — 토큰이 stale/missing 임을 의미하므로 재시도해도 동일.
// 4000~4999 범위는 RFC 6455 에서 애플리케이션이 자유롭게 정의 가능한 영역.
// 본 프로젝트 BE 는 4401(인증 누락/만료) / 4403(권한 부족) 을 사용한다 (wsClient.ts 주석 참고).
const AUTH_FAILURE_CLOSE_CODES = new Set([4401, 4403]);

/** AdminLayout 등이 listen 하여 로그아웃·재로그인 유도를 일괄 처리할 수 있도록 발행하는 window 이벤트. */
export const WS_AUTH_FAILURE_EVENT = 'apro:ws-auth-failure';

export function useWebSocket<T = unknown>(path: string | null, options: Options<T> = {}) {
  const { enabled = true, onMessage, onOpen, onClose, onAuthFailure } = options;

  // 콜백 ref — 의존성 배열에 콜백을 넣지 않아도 최신 값을 참조하게 한다.
  // ref.current 갱신은 render 중이 아닌 커밋 단계(useEffect)에서 수행해야
  // react-hooks/refs 룰을 위반하지 않는다. deps 없는 useEffect 라 매 렌더 후 1회 동기화.
  const onMessageRef = useRef(onMessage);
  const onOpenRef = useRef(onOpen);
  const onCloseRef = useRef(onClose);
  const onAuthFailureRef = useRef(onAuthFailure);
  useEffect(() => {
    onMessageRef.current = onMessage;
    onOpenRef.current = onOpen;
    onCloseRef.current = onClose;
    onAuthFailureRef.current = onAuthFailure;
  });

  useEffect(() => {
    if (!enabled || !path) return;

    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let retryCount = 0;
    let stopped = false;

    const connect = () => {
      if (stopped) return;
      const url = wsUrl(path);
      ws = new WebSocket(url);

      ws.onopen = () => {
        retryCount = 0;
        onOpenRef.current?.();
      };

      ws.onmessage = (e) => {
        try {
          const data = JSON.parse(e.data);
          onMessageRef.current?.(data);
        } catch {
          // JSON 아닌 메시지는 무시 (서버 closing reason 등)
        }
      };

      ws.onerror = () => {
        // onclose 가 뒤따라 호출되므로 별도 처리 없음.
      };

      ws.onclose = (event) => {
        onCloseRef.current?.();
        if (stopped) return;

        // 인증 거절 (4401/4403) 은 토큰이 갱신되지 않는 한 무한 실패하므로 재시도 중단.
        // 이전엔 무조건 지수 백오프 재시도 → vite proxy 가 실패한 WS 요청으로 도배되며
        // dev 서버가 stuck 되고 브라우저 freeze 까지 이어졌다.
        if (AUTH_FAILURE_CLOSE_CODES.has(event.code)) {
          stopped = true;
          // BE 가 명시적으로 거절했음을 콘솔로도 알린다 (재로그인 유도).
          console.warn(
            `[useWebSocket] auth rejected (code=${event.code}, reason="${event.reason}") — giving up retry. path=${path}`,
          );
          onAuthFailureRef.current?.(event.code);
          // 앱 어디서든 한 번에 처리할 수 있게 window 이벤트도 발행.
          // AdminLayout 의 AuthenticatedShell 이 listen → logout + /admin/login redirect.
          window.dispatchEvent(
            new CustomEvent(WS_AUTH_FAILURE_EVENT, {
              detail: { code: event.code, reason: event.reason, path },
            }),
          );
          return;
        }

        // 그 외 비정상 종료 (네트워크 일시 장애 등) 는 지수 백오프 재연결.
        // 1s, 2s, 4s, ... 최대 30s
        const delay = Math.min(30_000, 1000 * 2 ** Math.min(retryCount, 5));
        retryCount += 1;
        reconnectTimer = setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      stopped = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws && ws.readyState !== WebSocket.CLOSED) {
        ws.close();
      }
    };
  }, [path, enabled]);
}
