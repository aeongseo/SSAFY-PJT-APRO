"""services.events 단위 테스트 (INFRA-295).

채널 키 빌더와 emit_*_async 헬퍼가 broadcast 매니저에 정확한 채널/페이로드로
전달하는지 검증한다. threadsafe 변형은 이벤트 루프 의존이라 단위 테스트 대신
emit_async 의 thin wrapper 동작만 확인.
"""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from services import events


# ── 채널 키 빌더 ────────────────────────────────────────────────────────────


def test_channel_robot_location_format():
    assert events.channel_robot_location(7) == "robot:7:location"


def test_channel_robot_status_format():
    assert events.channel_robot_status(42) == "robot:42:status"


def test_channel_parking_status_constant():
    assert events.CHANNEL_PARKING_STATUS == "parking:status"


# ── async emit ──────────────────────────────────────────────────────────────


def _make_app(broadcast_mock: AsyncMock) -> MagicMock:
    app = MagicMock()
    app.state.broadcast = MagicMock()
    app.state.broadcast.broadcast = broadcast_mock
    return app


@pytest.mark.asyncio
async def test_emit_location_update_async_calls_broadcast_with_payload():
    bm = AsyncMock()
    app = _make_app(bm)
    t = datetime(2026, 5, 15, tzinfo=timezone.utc)

    await events.emit_location_update_async(app, 1, 1.0, 2.0, 90.0, t)

    bm.assert_awaited_once_with(
        "robot:1:location",
        {"robot_id": 1, "pos_x": 1.0, "pos_y": 2.0, "heading": 90.0, "time": t},
    )


@pytest.mark.asyncio
async def test_emit_robot_status_changed_async_includes_task_id():
    bm = AsyncMock()
    app = _make_app(bm)

    await events.emit_robot_status_changed_async(app, 2, "moving", task_id=99)

    bm.assert_awaited_once_with(
        "robot:2:status",
        {"robot_id": 2, "status": "moving", "task_id": 99},
    )


@pytest.mark.asyncio
async def test_emit_robot_status_changed_async_defaults_task_id_to_none():
    bm = AsyncMock()
    app = _make_app(bm)

    await events.emit_robot_status_changed_async(app, 3, "idle")

    bm.assert_awaited_once_with(
        "robot:3:status",
        {"robot_id": 3, "status": "idle", "task_id": None},
    )


@pytest.mark.asyncio
async def test_emit_slot_status_changed_async_includes_event_label():
    bm = AsyncMock()
    app = _make_app(bm)

    await events.emit_slot_status_changed_async(
        app, slot_id=10, slot_code="P1-7", status="reserved", record_id=200,
    )

    bm.assert_awaited_once_with(
        "parking:status",
        {
            "event": "slot_status_changed",
            "slot_id": 10,
            "slot_code": "P1-7",
            "status": "reserved",
            "record_id": 200,
        },
    )


# ── _schedule_in_loop 가드 ──────────────────────────────────────────────────


def test_schedule_in_loop_warns_when_loop_missing():
    """이벤트 루프 없을 때 broadcast 건너뛰고 코루틴 정리 (RuntimeWarning 방지)."""
    app = MagicMock()
    app.state = MagicMock()
    app.state.loop = None

    async def _dummy():  # pragma: no cover — close() 만 호출되므로 본문 실행 안 됨
        pass

    coro = _dummy()
    events._schedule_in_loop(app, coro)
    # close() 가 호출됐는지 확인 — 닫힌 코루틴을 다시 await 하면 RuntimeError
    with pytest.raises(RuntimeError):
        # close 된 코루틴은 await 시 RuntimeError("cannot reuse already awaited coroutine")
        import asyncio
        asyncio.get_event_loop().run_until_complete(coro)
