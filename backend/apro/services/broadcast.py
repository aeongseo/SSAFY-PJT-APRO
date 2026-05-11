"""WebSocket 브로드캐스트 매니저.

채널별로 활성 WebSocket 연결을 보관하고, broadcast() 호출 시 해당 채널 구독자
모두에게 메시지를 전송한다.

단일 워커 전제의 인메모리 구현. 향후 멀티 워커 운영 시 Redis Pub/Sub 백엔드로
교체하더라도 호출부(emit_* 헬퍼)는 변경 없이 동작하도록 인터페이스를 추상화한다.

채널 키 컨벤션:
  robot:{id}:location   — 로봇 위치 업데이트
  robot:{id}:status     — 로봇 상태 변경
  parking:status        — 슬롯/주차 상태 변경
"""
import asyncio
import json
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)

# 슬로우 클라이언트 보호용 큐 크기. 초과 시 연결을 강제 종료한다.
# 로봇 위치는 초당 수~수십 건 push될 수 있으므로 여유 있게 잡되 무한 누적은 차단.
_PER_CONNECTION_QUEUE_SIZE = 100


class _Subscriber:
    """단일 WebSocket 연결과 그 큐를 묶은 구조체."""

    __slots__ = ("ws", "queue", "sender_task")

    def __init__(self, ws: WebSocket):
        self.ws = ws
        self.queue: asyncio.Queue[str] = asyncio.Queue(
            maxsize=_PER_CONNECTION_QUEUE_SIZE
        )
        self.sender_task: asyncio.Task | None = None


class ConnectionManager:
    """채널별 WebSocket 연결을 관리하고 메시지를 fan-out 한다.

    asyncio.Lock으로 connect/disconnect 동시성을 보호한다.
    broadcast는 채널별 구독자 큐에 enqueue만 하고, 실제 전송은 구독자별 sender_task가 수행한다.
    이 분리 덕분에 한 클라이언트가 느려도 다른 클라이언트로의 전송이 막히지 않는다.
    """

    def __init__(self) -> None:
        self._channels: dict[str, set[_Subscriber]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, channel: str, ws: WebSocket) -> _Subscriber:
        """WS 핸드셰이크 후 호출. 구독자를 채널에 등록하고 sender 태스크를 시작한다."""
        await ws.accept()
        sub = _Subscriber(ws)
        sub.sender_task = asyncio.create_task(self._sender_loop(channel, sub))

        async with self._lock:
            self._channels[channel].add(sub)

        logger.info(
            "[ws] connect | channel=%s subscribers=%d",
            channel, len(self._channels[channel]),
        )
        return sub

    async def disconnect(self, channel: str, sub: _Subscriber) -> None:
        """구독자를 채널에서 제거하고 sender 태스크를 정리한다."""
        async with self._lock:
            self._channels[channel].discard(sub)
            remaining = len(self._channels[channel])
            if remaining == 0:
                self._channels.pop(channel, None)

        if sub.sender_task and not sub.sender_task.done():
            sub.sender_task.cancel()
            try:
                await sub.sender_task
            except (asyncio.CancelledError, Exception):
                pass

        logger.info("[ws] disconnect | channel=%s subscribers=%d", channel, remaining)

    async def broadcast(self, channel: str, message: dict[str, Any]) -> None:
        """채널 구독자 전원에게 메시지를 전송한다 (비동기 enqueue).

        큐가 가득 찬 구독자는 슬로우 클라이언트로 간주하고 강제 종료한다.
        """
        payload = json.dumps(message, default=_json_default)

        async with self._lock:
            subscribers = list(self._channels.get(channel, ()))

        if not subscribers:
            return

        for sub in subscribers:
            try:
                sub.queue.put_nowait(payload)
            except asyncio.QueueFull:
                logger.warning(
                    "[ws] slow client → 강제 종료 | channel=%s",
                    channel,
                )
                # sender_task 만 cancel 하면 WS 연결은 살아 있어 클라이언트가
                # 끊김을 인지 못한다. ws.close() 까지 호출해 핸들러의 receive 루프가
                # WebSocketDisconnect 를 받게 한 뒤 disconnect 정리가 일어나도록 한다.
                if sub.sender_task and not sub.sender_task.done():
                    sub.sender_task.cancel()
                try:
                    await sub.ws.close(code=1008)  # 1008: policy violation
                except Exception:
                    # 이미 닫혔거나 네트워크 오류면 핸들러가 정리한다.
                    pass

    async def send_direct(self, ws: WebSocket, message: dict[str, Any]) -> None:
        """특정 WS에 직접 전송 (초기 push 등 채널 fan-out 무관한 1:1 전송용)."""
        payload = json.dumps(message, default=_json_default)
        await ws.send_text(payload)

    async def _sender_loop(self, channel: str, sub: _Subscriber) -> None:
        """구독자 전용 송신 루프. 큐에서 꺼내 WS로 전송한다.

        WS 측 오류나 cancel 발생 시 조용히 종료. 실제 disconnect는 핸들러가 처리한다.
        """
        try:
            while True:
                payload = await sub.queue.get()
                await sub.ws.send_text(payload)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.debug("[ws] sender_loop 종료 | channel=%s", channel, exc_info=True)


def _json_default(obj: Any):
    """datetime 등 기본 json.dumps가 못 다루는 타입을 ISO 8601로 직렬화."""
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")
