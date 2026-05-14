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
}

export function useWebSocket<T = unknown>(path: string | null, options: Options<T> = {}) {
  const { enabled = true, onMessage, onOpen, onClose } = options;

  // 콜백 ref — 의존성 배열에 콜백을 넣지 않아도 최신 값을 참조하게 한다.
  // ref.current 갱신은 render 중이 아닌 커밋 단계(useEffect)에서 수행해야
  // react-hooks/refs 룰을 위반하지 않는다. deps 없는 useEffect 라 매 렌더 후 1회 동기화.
  const onMessageRef = useRef(onMessage);
  const onOpenRef = useRef(onOpen);
  const onCloseRef = useRef(onClose);
  useEffect(() => {
    onMessageRef.current = onMessage;
    onOpenRef.current = onOpen;
    onCloseRef.current = onClose;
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

      ws.onclose = () => {
        onCloseRef.current?.();
        if (stopped) return;
        // 지수 백오프 재연결 — 1s, 2s, 4s, ... 최대 30s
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
