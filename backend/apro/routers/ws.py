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

인증 (INFRA-292):
  핸드셰이크 query 파라미터 `?token=<JWT>` 로 어드민 토큰을 받는다 (브라우저 WS
  API 가 Authorization 헤더를 보낼 수 없어 헤더 방식 대신 query 사용).
  유효하지 않거나 role != admin 이면 code 4401 로 핸드셰이크 거절.
  FE 어드민 대시보드는 인증 후 토큰을 받아 ws URL 에 자동으로 첨부한다.
"""
import asyncio
import logging

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from database import SessionLocal
from models.robot import Robot
from models.robot_location_log import RobotLocationLog
from services.auth import verify_ws_token
from services.events import (
    CHANNEL_PARKING_STATUS,
    channel_robot_location,
    channel_robot_status,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/ws", tags=["websocket"])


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


# 동기 SQLAlchemy 호출은 이벤트 루프를 블로킹하므로 run_in_executor 로 감싼다.
# async SQLAlchemy 로 교체하기 전까지의 임시 패턴 (다른 동기 라우터들과 일관성 유지).

def _query_robot(robot_id: int) -> Robot | None:
    db: Session = SessionLocal()
    try:
        return db.query(Robot).filter(Robot.id == robot_id).first()
    finally:
        db.close()


def _query_latest_location(robot_id: int) -> RobotLocationLog | None:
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


async def _get_robot(robot_id: int) -> Robot | None:
    return await asyncio.get_running_loop().run_in_executor(
        None, _query_robot, robot_id
    )


async def _get_latest_location(robot_id: int) -> RobotLocationLog | None:
    return await asyncio.get_running_loop().run_in_executor(
        None, _query_latest_location, robot_id
    )


# ── 엔드포인트 ────────────────────────────────────────────────────────────────

@router.websocket("/robots/{robot_id}/location")
async def ws_robot_location(
    websocket: WebSocket,
    robot_id: int,
    token: str | None = Query(None),
):
    """로봇 위치 실시간 스트림.

    연결 직후 최신 위치 1건을 초기 push 한다. 이후 state_handler 가 emit 하는
    location_update 이벤트를 그대로 전달한다.
    """
    if verify_ws_token(token) is None:
        await _close_with(websocket, code=4401, reason="unauthorized")
        return

    robot = await _get_robot(robot_id)
    if robot is None:
        await _close_with(websocket, code=4404, reason="robot not found")
        return

    # 초기 push 데이터를 connect 이전에 조회한다.
    # connect 후 조회하면 그 사이 broadcast 가 도착해 [신규 → 초기] 역순으로 보일 수 있다.
    latest = await _get_latest_location(robot_id)

    manager = websocket.app.state.broadcast
    channel = channel_robot_location(robot_id)
    sub = await manager.connect(channel, websocket)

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
async def ws_robot_status(
    websocket: WebSocket,
    robot_id: int,
    token: str | None = Query(None),
):
    """로봇 상태 실시간 스트림.

    연결 직후 현재 robot.status 를 초기 push 한다.
    """
    if verify_ws_token(token) is None:
        await _close_with(websocket, code=4401, reason="unauthorized")
        return

    robot = await _get_robot(robot_id)
    if robot is None:
        await _close_with(websocket, code=4404, reason="robot not found")
        return

    # 초기 push 데이터(현재 status)는 robot 객체에 이미 들어있으므로 추가 조회 불필요.
    initial_status = robot.status

    manager = websocket.app.state.broadcast
    channel = channel_robot_status(robot_id)
    sub = await manager.connect(channel, websocket)

    # 초기 push: 현재 상태. task_id 는 robot 테이블에 별도 보관되지 않으므로 null 로 둔다.
    # (이후 state 메시지 수신 시 정확한 currentTaskId 가 갱신 push 된다.)
    await manager.send_direct(
        websocket,
        {
            "robot_id": robot_id,
            "status": initial_status,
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
async def ws_parking_status(
    websocket: WebSocket,
    token: str | None = Query(None),
):
    """주차 슬롯/입출차 상태 변경 스트림.

    변경 이벤트 채널이므로 초기 push 하지 않는다.
    클라이언트는 GET /slots 로 초기 스냅샷을 별도 조회한다.
    """
    if verify_ws_token(token) is None:
        await _close_with(websocket, code=4401, reason="unauthorized")
        return

    manager = websocket.app.state.broadcast
    sub = await manager.connect(CHANNEL_PARKING_STATUS, websocket)

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(CHANNEL_PARKING_STATUS, sub)
