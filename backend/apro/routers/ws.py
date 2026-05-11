"""WebSocket 실시간 스트림 엔드포인트.

세 채널을 구독자에게 fan-out 한다.
  WS /ws/robots/{robot_id}/location   ─ 로봇 위치 push
  WS /ws/robots/{robot_id}/status     ─ 로봇 상태 변경 push
  WS /ws/parking/status               ─ 슬롯/주차 상태 변경 push

연결 직후 1회 초기 push (로봇 채널만):
  - 로봇 정지 상태일 때 클라이언트가 "데이터 없음" 빈 화면을 보지 않도록
    DB에서 최신 위치/상태를 한 번 즉시 push 한다.
  - parking:status 는 변경 이벤트 채널이므로 초기 push 하지 않는다
    (클라이언트는 GET /slots 로 초기 스냅샷을 받고 WS 는 변경만 듣는다).

인증·인가 없음 (사내 대시보드 전용, 명세 미정의).
"""
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from database import SessionLocal
from models.robot import Robot
from models.robot_location_log import RobotLocationLog
from services.events import (
    CHANNEL_PARKING_STATUS,
    channel_robot_location,
    channel_robot_status,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ws", tags=["websocket"])


# ── 헬퍼 ─────────────────────────────────────────────────────────────────────

async def _close_with(ws: WebSocket, code: int, reason: str) -> None:
    """accept 이후 거부 사유를 알리고 종료한다.

    핸드셰이크 이전 close 는 표준 HTTP 4xx 가 아닌 모호한 동작을 보이므로,
    먼저 accept → 사유 전송 → close 순으로 처리한다.
    """
    try:
        await ws.accept()
        await ws.send_json({"error": reason})
    except Exception:
        pass
    await ws.close(code=code)


def _get_robot_id(robot_id: int) -> Robot | None:
    """robot_id 가 등록된 로봇인지 확인한다."""
    db: Session = SessionLocal()
    try:
        return db.query(Robot).filter(Robot.id == robot_id).first()
    finally:
        db.close()


def _get_latest_location(robot_id: int) -> RobotLocationLog | None:
    db: Session = SessionLocal()
    try:
        return (
            db.query(RobotLocationLog)
            .filter(RobotLocationLog.robot_id == robot_id)
            .order_by(RobotLocationLog.time.desc())
            .first()
        )
    finally:
        db.close()


# ── 엔드포인트 ────────────────────────────────────────────────────────────────

@router.websocket("/robots/{robot_id}/location")
async def ws_robot_location(websocket: WebSocket, robot_id: int):
    """로봇 위치 실시간 스트림.

    연결 직후 최신 위치 1건을 초기 push 한다. 이후 state_handler 가 emit 하는
    location_update 이벤트를 그대로 전달한다.
    """
    robot = _get_robot_id(robot_id)
    if robot is None:
        await _close_with(websocket, code=4404, reason="robot not found")
        return

    manager = websocket.app.state.broadcast
    channel = channel_robot_location(robot_id)
    sub = await manager.connect(channel, websocket)

    # 초기 push (있을 때만).
    latest = _get_latest_location(robot_id)
    if latest is not None:
        await manager.send_direct(
            websocket,
            {
                "robot_id": robot_id,
                "pos_x": latest.pos_x,
                "pos_y": latest.pos_y,
                "heading": latest.heading,
                "time": latest.time,
            },
        )

    try:
        # 클라이언트는 send 하지 않지만, 연결 유지를 위해 수신 루프를 돈다.
        # 연결이 끊기면 receive_text() 가 WebSocketDisconnect 를 일으킨다.
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(channel, sub)


@router.websocket("/robots/{robot_id}/status")
async def ws_robot_status(websocket: WebSocket, robot_id: int):
    """로봇 상태 실시간 스트림.

    연결 직후 현재 robot.status 를 초기 push 한다.
    """
    robot = _get_robot_id(robot_id)
    if robot is None:
        await _close_with(websocket, code=4404, reason="robot not found")
        return

    manager = websocket.app.state.broadcast
    channel = channel_robot_status(robot_id)
    sub = await manager.connect(channel, websocket)

    # 초기 push: 현재 상태. task_id 는 state_handler 가 보내는 currentTaskId 와 동등한 정보가
    # robot 테이블에 별도로 보관되지 않으므로 일단 null 로 둔다.
    # (이후 state 메시지 수신 시 정확한 currentTaskId 가 갱신 push 된다.)
    await manager.send_direct(
        websocket,
        {
            "robot_id": robot_id,
            "status": robot.status,
            "task_id": None,
        },
    )

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(channel, sub)


@router.websocket("/parking/status")
async def ws_parking_status(websocket: WebSocket):
    """주차 슬롯/입출차 상태 변경 스트림.

    변경 이벤트 채널이므로 초기 push 하지 않는다.
    클라이언트는 GET /slots 로 초기 스냅샷을 별도 조회한다.
    """
    manager = websocket.app.state.broadcast
    sub = await manager.connect(CHANNEL_PARKING_STATUS, websocket)

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(CHANNEL_PARKING_STATUS, sub)
