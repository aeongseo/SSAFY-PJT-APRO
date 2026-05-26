"""WebSocket 브로드캐스트용 이벤트 발행 헬퍼.

호출 컨텍스트가 두 가지라 헬퍼도 두 종류로 나뉜다.

- async 컨텍스트 (FastAPI 라우터 등): emit_*_async() 를 await
- 동기 컨텍스트 (state_handler 처럼 run_in_executor 스레드): emit_*_threadsafe() 사용
  내부에서 asyncio.run_coroutine_threadsafe 로 메인 이벤트 루프에 broadcast 를 스케줄한다.
"""
import asyncio
import logging
from datetime import datetime
from typing import Any

from fastapi import FastAPI

logger = logging.getLogger(__name__)


# 채널 키 빌더 ────────────────────────────────────────────────────────────────

def channel_robot_location(robot_id: int) -> str:
    return f"robot:{robot_id}:location"


def channel_robot_status(robot_id: int) -> str:
    return f"robot:{robot_id}:status"


CHANNEL_PARKING_STATUS = "parking:status"


# async emit ──────────────────────────────────────────────────────────────────

async def emit_location_update_async(
    app: FastAPI,
    robot_id: int,
    pos_x: float,
    pos_y: float,
    heading: float,
    time: datetime,
) -> None:
    await app.state.broadcast.broadcast(
        channel_robot_location(robot_id),
        {
            "robot_id": robot_id,
            "pos_x": pos_x,
            "pos_y": pos_y,
            "heading": heading,
            "time": time,
        },
    )


async def emit_robot_status_changed_async(
    app: FastAPI,
    robot_id: int,
    status: str,
    task_id: int | None = None,
) -> None:
    await app.state.broadcast.broadcast(
        channel_robot_status(robot_id),
        {
            "robot_id": robot_id,
            "status": status,
            "task_id": task_id,
        },
    )


async def emit_slot_status_changed_async(
    app: FastAPI,
    slot_id: int,
    slot_code: str,
    status: str,
    record_id: int | None = None,
) -> None:
    await app.state.broadcast.broadcast(
        CHANNEL_PARKING_STATUS,
        {
            "event": "slot_status_changed",
            "slot_id": slot_id,
            "slot_code": slot_code,
            "status": status,
            "record_id": record_id,
        },
    )


# threadsafe emit (state_handler 등 executor 스레드 용) ───────────────────────

def _schedule_in_loop(app: FastAPI, coro) -> None:
    """현재 스레드가 비동기 루프 외부일 때, 메인 루프에 코루틴을 안전하게 스케줄한다."""
    loop: asyncio.AbstractEventLoop | None = getattr(app.state, "loop", None)
    if loop is None or not loop.is_running():
        logger.warning("[events] 이벤트 루프 없음 — broadcast 건너뜀")
        coro.close()  # 예약 안 한 코루틴은 닫아 RuntimeWarning 방지
        return
    asyncio.run_coroutine_threadsafe(coro, loop)


def emit_location_update_threadsafe(
    app: FastAPI,
    robot_id: int,
    pos_x: float,
    pos_y: float,
    heading: float,
    time: datetime,
) -> None:
    _schedule_in_loop(
        app,
        emit_location_update_async(app, robot_id, pos_x, pos_y, heading, time),
    )


def emit_robot_status_changed_threadsafe(
    app: FastAPI,
    robot_id: int,
    status: str,
    task_id: int | None = None,
) -> None:
    _schedule_in_loop(
        app,
        emit_robot_status_changed_async(app, robot_id, status, task_id),
    )


def emit_slot_status_changed_threadsafe(
    app: FastAPI,
    slot_id: int,
    slot_code: str,
    status: str,
    record_id: int | None = None,
) -> None:
    _schedule_in_loop(
        app,
        emit_slot_status_changed_async(app, slot_id, slot_code, status, record_id),
    )
