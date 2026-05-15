"""services.broadcast.ConnectionManager 단위 테스트 (INFRA-295).

WebSocket 은 AsyncMock 으로 끊고 fan-out / 슬로우 클라이언트 보호 / disconnect
정리 등 매니저 자체의 로직을 검증한다.
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest

from services import broadcast


def _fake_ws() -> AsyncMock:
    ws = AsyncMock()
    ws.accept = AsyncMock()
    ws.send_text = AsyncMock()
    ws.close = AsyncMock()
    return ws


# ── connect / disconnect 기본 동작 ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_connect_accepts_and_adds_subscriber():
    mgr = broadcast.ConnectionManager()
    ws = _fake_ws()

    sub = await mgr.connect("ch1", ws)

    ws.accept.assert_awaited_once()
    assert sub in mgr._channels["ch1"]
    assert sub.sender_task is not None and not sub.sender_task.done()

    await mgr.disconnect("ch1", sub)


@pytest.mark.asyncio
async def test_disconnect_removes_subscriber_and_cancels_sender():
    mgr = broadcast.ConnectionManager()
    ws = _fake_ws()
    sub = await mgr.connect("ch1", ws)

    await mgr.disconnect("ch1", sub)

    assert "ch1" not in mgr._channels  # 마지막 구독자 제거되면 채널 키 자체 삭제
    assert sub.sender_task.done()


@pytest.mark.asyncio
async def test_disconnect_keeps_channel_when_others_remain():
    mgr = broadcast.ConnectionManager()
    ws1, ws2 = _fake_ws(), _fake_ws()
    sub1 = await mgr.connect("ch1", ws1)
    sub2 = await mgr.connect("ch1", ws2)

    await mgr.disconnect("ch1", sub1)

    assert sub2 in mgr._channels["ch1"]
    assert sub1 not in mgr._channels["ch1"]

    await mgr.disconnect("ch1", sub2)


# ── broadcast fan-out ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_broadcast_no_subscribers_is_noop():
    mgr = broadcast.ConnectionManager()
    # 채널에 아무도 없을 때 broadcast — 예외 없이 통과해야 한다.
    await mgr.broadcast("empty-ch", {"x": 1})


@pytest.mark.asyncio
async def test_broadcast_delivers_payload_to_all_subscribers():
    mgr = broadcast.ConnectionManager()
    ws_a, ws_b = _fake_ws(), _fake_ws()
    sub_a = await mgr.connect("ch1", ws_a)
    sub_b = await mgr.connect("ch1", ws_b)

    await mgr.broadcast("ch1", {"event": "hello"})

    # sender_task 가 큐를 꺼내 send_text 할 시간을 짧게 부여.
    await asyncio.sleep(0.05)

    payload = json.dumps({"event": "hello"})
    ws_a.send_text.assert_awaited_with(payload)
    ws_b.send_text.assert_awaited_with(payload)

    await mgr.disconnect("ch1", sub_a)
    await mgr.disconnect("ch1", sub_b)


@pytest.mark.asyncio
async def test_broadcast_serializes_datetime_via_isoformat():
    mgr = broadcast.ConnectionManager()
    ws = _fake_ws()
    sub = await mgr.connect("ch1", ws)
    t = datetime(2026, 5, 15, 12, 0, tzinfo=timezone.utc)

    await mgr.broadcast("ch1", {"time": t})
    await asyncio.sleep(0.05)

    sent = ws.send_text.await_args.args[0]
    body = json.loads(sent)
    assert body["time"] == t.isoformat()

    await mgr.disconnect("ch1", sub)


@pytest.mark.asyncio
async def test_broadcast_terminates_slow_client_on_queuefull(monkeypatch):
    """큐 가득 차면 ws.close(1008) 호출 + sender_task cancel."""
    mgr = broadcast.ConnectionManager()
    ws = _fake_ws()
    sub = await mgr.connect("ch1", ws)

    # 큐를 인위적으로 채워 put_nowait 실패 유도.
    for i in range(broadcast._PER_CONNECTION_QUEUE_SIZE):
        sub.queue.put_nowait("filler")

    await mgr.broadcast("ch1", {"event": "should-trigger-close"})
    # close 와 cancel 처리 대기.
    await asyncio.sleep(0.05)

    ws.close.assert_awaited_with(code=1008)
    assert sub.sender_task.done() or sub.sender_task.cancelled()

    await mgr.disconnect("ch1", sub)


# ── send_direct ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_send_direct_serializes_and_calls_ws_send():
    mgr = broadcast.ConnectionManager()
    ws = _fake_ws()
    await mgr.send_direct(ws, {"hello": "world"})
    ws.send_text.assert_awaited_with(json.dumps({"hello": "world"}))


# ── _json_default ───────────────────────────────────────────────────────────


def test_json_default_uses_isoformat_for_datetime():
    t = datetime(2026, 5, 15, tzinfo=timezone.utc)
    assert broadcast._json_default(t) == t.isoformat()


def test_json_default_raises_on_unknown_type():
    class _Weird:
        pass

    with pytest.raises(TypeError):
        broadcast._json_default(_Weird())
