"""
VDA5050 state 토픽 메시지 수신 처리기.

로봇이 uagv/v2/apro/{robot_code}/state 토픽으로 보내는 상태 페이로드를 파싱하고
DB에 반영하는 모든 처리를 이 모듈에서 담당한다.

state 페이로드 주요 필드:
  headerId       : 메시지 일련번호 (Int)
  timestamp      : 메시지 생성 시각 (ISO 8601 String)
  serialNumber   : 로봇 식별 코드 (예: "robot1")
  agvPosition    : 실시간 좌표 {x, y, theta, mapId, positionInitialized}
  robotStatus    : 로봇 상태 (idle | moving | moving_done | ... | estop)
  currentTaskId  : 현재 수행 중인 태스크 ID (Int, 없으면 null)
  lastAck        : 마지막 태스크 응답 {taskId, ackType("received"|"done"), timestamp}
  errors         : 장애 정보 배열 [{errorType, errorLevel, errorDescription, taskId}]
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import insert as pg_insert

from database import SessionLocal
from graph.pathfinder import find_path_without_conflict
from models.robot import Robot
from models.robot_location_log import RobotLocationLog
from models.robot_task import RobotTask
from mqtt.publisher import publish_order
from services.events import (
    emit_location_update_threadsafe,
    emit_robot_status_changed_threadsafe,
)
from services.path_service import STANDBY_NODE
from services.reservation import release_path, reserve_path
from vda5050.order_builder import new_order_id, next_header_id
from vda5050.schemas import build_order

logger = logging.getLogger(__name__)

_DEFAULT_SPEED: float = 60.0  # dispatcher.py와 동일한 값

# robot 테이블의 status 컬럼이 허용하는 값 집합 (DB Enum과 동기화)
_VALID_ROBOT_STATUSES = {
    "idle", "moving", "moving_done",
    "lifting", "lifting_done",
    "lowering", "lowering_done",
    "estop",
}


def handle_state_message(app, robot_code: str, raw_payload: bytes) -> None:
    """
    state 토픽으로 수신된 메시지를 파싱한다.

    aiomqtt는 비동기 컨텍스트에서 호출되지만 이 함수는 동기 SQLAlchemy 세션을
    사용하므로 run_in_executor 로 별도 스레드에서 호출된다.

    Args:
        app        : FastAPI 앱 인스턴스 (app.state.redis 등 접근용)
        robot_code : 토픽에서 추출한 로봇 식별자 (예: "robot1")
        raw_payload: MQTT 메시지 바이트 페이로드
    """
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError:
        logger.warning("[state] JSON 파싱 실패 | robot=%s payload=%s", robot_code, raw_payload)
        return

    # ── 위치 파싱 (agvPosition 객체) ──────────────────────────────────────────
    # 시계열 위치 로그(robot_location_log)에 저장하고 대시보드 WebSocket 전송에도 사용한다.
    # robot 테이블에는 좌표를 저장하지 않는다 (current_node_id 만 move 태스크 완료 시 갱신).
    agv_position = payload.get("agvPosition") or {}
    pos_x     = agv_position.get("x")
    pos_y     = agv_position.get("y")
    pos_theta = agv_position.get("theta")

    # ── 메시지 타임스탬프 파싱 ────────────────────────────────────────────────
    # VDA5050 spec: ISO 8601. 누락 시 수신 시각으로 fallback.
    msg_timestamp = _parse_timestamp(payload.get("timestamp"))

    # ── 로봇 상태 및 현재 태스크 파싱 ─────────────────────────────────────────
    robot_status    = payload.get("robotStatus")
    current_task_id = payload.get("currentTaskId")

    # ── 마지막 태스크 ACK 파싱 ────────────────────────────────────────────────
    last_ack    = payload.get("lastAck") or {}
    ack_task_id = last_ack.get("taskId")
    ack_type    = last_ack.get("ackType")  # "received" | "done"

    # ── 장애 정보 파싱 ────────────────────────────────────────────────────────
    errors = payload.get("errors") or []

    logger.info(
        "[state] 수신 | robot=%s status=%s pos=(%.2f,%.2f) task_id=%s ack=%s/%s errors=%d",
        robot_code,
        robot_status,
        pos_x or 0.0,
        pos_y or 0.0,
        current_task_id,
        ack_task_id,
        ack_type,
        len(errors),
    )

    # ── DB 업데이트 ────────────────────────────────────────────────────────────
    # 트랜잭션 중에는 외부 부수효과(이벤트 발행)를 피하고, 어떤 변화가 일어났는지
    # 정보만 모은다. 실제 발행은 commit 성공 후에 수행한다 (rollback 시 잘못된 push 방지).
    db = SessionLocal()
    standby_info = None
    status_change: tuple[int, str] | None = None
    location_inserted: tuple[int, float, float, float] | None = None
    try:
        status_change = _update_robot_status(db, robot_code, robot_status)

        # 위치 시계열 로그 적재.
        # robot 등록 여부와 좌표 유효성을 모두 만족할 때만 INSERT 한다.
        location_inserted = _insert_location_log(
            db, robot_code, msg_timestamp, pos_x, pos_y, pos_theta
        )

        # ackType 에 따라 태스크 상태를 전이한다.
        if ack_task_id is not None:
            if ack_type == "received":
                _mark_task_in_progress(db, ack_task_id)
            elif ack_type == "done":
                standby_info = _mark_task_done(db, app, robot_code, ack_task_id)

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("[state] DB 업데이트 실패 | robot=%s", robot_code)
        # 롤백된 트랜잭션의 이벤트는 발행하지 않는다.
        return
    finally:
        db.close()

    # ── WebSocket 브로드캐스트 (commit 후) ─────────────────────────────────────
    if location_inserted is not None:
        rid, lx, ly, lh = location_inserted
        emit_location_update_threadsafe(app, rid, lx, ly, lh, msg_timestamp)

    if status_change is not None:
        rid, new_status = status_change
        emit_robot_status_changed_threadsafe(app, rid, new_status, current_task_id)

    # Todo 4: DB 커밋 후 standby 태스크를 비동기로 발행한다.
    # run_in_executor 스레드에서 async publish를 호출하기 위해 run_coroutine_threadsafe를 사용한다.
    if standby_info is not None:
        loop = getattr(app.state, "loop", None)
        if loop is not None and loop.is_running():
            asyncio.run_coroutine_threadsafe(
                _send_standby_task(app, robot_code, standby_info),
                loop,
            )
        else:
            logger.warning("[state] 이벤트 루프 없음 — standby 발행 건너뜀 | robot=%s", robot_code)


def _parse_timestamp(raw: str | None) -> datetime:
    """ISO 8601 문자열을 timezone-aware datetime으로 파싱한다.

    누락되거나 파싱 실패 시 수신 시각(UTC)으로 fallback 한다.
    'Z' suffix는 fromisoformat이 지원하지 않으므로 '+00:00'로 치환한다.
    """
    if not raw:
        return datetime.now(timezone.utc)
    try:
        normalized = raw.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        logger.warning("[state] timestamp 파싱 실패 | raw=%s", raw)
        return datetime.now(timezone.utc)


def _insert_location_log(
    db,
    robot_code: str,
    msg_time: datetime,
    pos_x: float | None,
    pos_y: float | None,
    heading: float | None,
) -> tuple[int, float, float, float] | None:
    """robot_location_log 에 위치 한 행을 INSERT 한다.

    - 좌표 중 하나라도 누락이면 건너뛴다 (NOT NULL 컬럼).
    - 미등록 robot_code 이면 FK 위반 회피를 위해 건너뛴다.
    - QoS 1 재전송으로 동일 (time, robot_id) 메시지가 중복 수신될 수 있으므로
      ON CONFLICT DO NOTHING 으로 무시한다. IntegrityError로 인한 트랜잭션
      롤백을 방지해 같은 트랜잭션의 로봇 상태 갱신·태스크 전이가 보호된다.

    Returns:
        INSERT 시도 시 (robot_id, pos_x, pos_y, heading). 좌표 누락/미등록 로봇이면 None.
        ON CONFLICT 로 실제 INSERT 가 일어나지 않은 경우도 True 로 간주해 발행한다
        (메시지를 받았다는 사실 자체가 위치 push 의 트리거).
    """
    if pos_x is None or pos_y is None or heading is None:
        return None

    robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
    if robot is None:
        # 미등록 로봇의 위치는 저장하지 않는다 (이미 _update_robot_status에서 경고 출력됨).
        return None

    stmt = pg_insert(RobotLocationLog).values(
        time=msg_time,
        robot_id=robot.id,
        pos_x=pos_x,
        pos_y=pos_y,
        heading=heading,
    ).on_conflict_do_nothing(index_elements=["time", "robot_id"])
    db.execute(stmt)
    return (robot.id, pos_x, pos_y, heading)


def _update_robot_status(db, robot_code: str, robot_status: str | None) -> tuple[int, str] | None:
    """
    robotStatus 값을 robot 테이블에 반영한다.

    - 알 수 없는 status 값은 무시한다 (DB Enum 위반 방지).
    - 현재 값과 동일하면 UPDATE를 건너뛴다 (불필요한 쓰기 제거).

    Returns:
        실제로 status 가 변경된 경우 (robot_id, new_status). 그 외 None.
    """
    if robot_status not in _VALID_ROBOT_STATUSES:
        # 로봇이 알 수 없는 상태를 보내면 경고만 남기고 DB는 건드리지 않는다.
        logger.warning("[state] 알 수 없는 robotStatus=%s | robot=%s", robot_status, robot_code)
        return None

    robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
    if robot is None:
        logger.warning("[state] 미등록 로봇 | robot_code=%s", robot_code)
        return None

    if robot.status == robot_status:
        # 이미 동일한 상태이면 UPDATE 불필요
        return None

    old_status = robot.status
    robot.status = robot_status
    logger.info("[state] robot.status 업데이트 | robot=%s %s→%s", robot_code, old_status, robot_status)
    return (robot.id, robot_status)


def _mark_task_in_progress(db, task_id: int) -> None:
    """
    로봇이 태스크를 수신했음을 확인(ackType="received")하면 해당 태스크를 in_progress로 전이한다.
    
    - pending → in_progress 만 허용한다. 이미 in_progress 이면 중복 ACK이므로 무시.
    - started_at 을 현재 시각으로 기록해 소요 시간 추적에 활용한다.
    """
    task = db.query(RobotTask).filter(RobotTask.id == task_id).first()
    if task is None:
        logger.warning("[state] 태스크 없음 | task_id=%s (received ACK)", task_id)
        return

    if task.status != "pending":
        # 동일 ACK이 여러 번 올 수 있으므로 이미 전이된 경우는 조용히 무시한다.
        logger.debug("[state] received ACK 무시 (이미 %s) | task_id=%s", task.status, task_id)
        return

    task.status = "in_progress"
    task.started_at = datetime.now(timezone.utc)
    logger.info("[state] 태스크 in_progress 전이 | task_id=%s", task_id)


def _mark_task_done(db, app, robot_code: str, task_id: int) -> dict | None:
    """
    로봇이 태스크를 완료했음을 확인(ackType="done")하면 해당 태스크를 done으로 전이한다.

    move 태스크인 경우 추가 처리:
      1. robot.current_node_id 를 경로의 마지막 apriltag_id 로 갱신한다.
         (다음 job 배정 시 출발 노드로 사용)
      2. release_path() 를 호출해 Redis에 등록된 예약을 해제한다.
         (다른 로봇의 경로 계획에 해당 노드들이 다시 사용 가능해진다)
      standby 목적지 move는 주차 슬롯과 무관한 대기 이동이므로 current_node_id 갱신에서 제외한다.

    모든 태스크 완료 후 다음 잡이 없으면 standby 복귀 태스크를 생성해 반환한다.
    반환값: standby 발행 정보 dict, 다음 잡이 있거나 불필요하면 None
    """
    task = db.query(RobotTask).filter(RobotTask.id == task_id).first()
    if task is None:
        logger.warning("[state] 태스크 없음 | task_id=%s (done ACK)", task_id)
        return None

    if task.status == "done":
        # 중복 ACK 방어: 이미 완료된 태스크는 재처리하지 않는다.
        logger.debug("[state] done ACK 무시 (이미 done) | task_id=%s", task_id)
        return None

    task.status = "done"
    task.completed_at = datetime.now(timezone.utc)
    logger.info("[state] 태스크 done 전이 | task_id=%s type=%s dest=%s", task_id, task.task_type, task.destination)

    robot = None  # move 태스크에서 조회한 robot 객체를 재사용한다.

    # move 태스크 완료 시 로봇 위치 갱신 및 경로 예약 해제
    if task.task_type == "move":
        path = task.path  # JSON 컬럼 → list[dict]

        # ── current_node_id 갱신 ───────────────────────────────────────────────
        # standby 복귀 이동은 다음 job 배정의 출발점으로 사용하지 않으므로 갱신에서 제외한다.
        if task.destination != "standby" and path:
            last_apriltag_id = path[-1]["apriltag_id"]
            robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
            if robot is not None:
                robot.current_node_id = last_apriltag_id
                logger.info(
                    "[state] robot.current_node_id 갱신 | robot=%s node_id=%s",
                    robot_code, last_apriltag_id,
                )

        # ── 경로 예약 해제 ─────────────────────────────────────────────────────
        # standby 포함 모든 move 완료 시 해제한다.
        # _create_standby_task()에서 reserve_path()를 호출하므로 반드시 release해야 한다.
        # path가 None이면 release_path() 내부의 for 루프에서 TypeError가 발생하므로 가드한다.
        if path:
            release_path(app.state.redis, robot_code, path)
            logger.info("[state] 경로 예약 해제 완료 | robot=%s task_id=%s", robot_code, task_id)

    # ── Todo 4: 남은 태스크 없으면 standby 복귀 ───────────────────────────────
    # pending·in_progress 태스크가 하나도 없을 때만 standby로 복귀한다.
    # 다음 잡이 이미 dispatch돼 있으면 해당 태스크가 pending에 남아 있으므로 이 분기에 진입하지 않는다.
    pending_count = (
        db.query(RobotTask)
        .filter(
            RobotTask.robot_id == task.robot_id,
            RobotTask.status.in_(["pending", "in_progress"]),
        )
        .count()
    )
    if pending_count == 0:
        if robot is None:
            robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
        if robot is not None:
            return _create_standby_task(db, app, robot, robot_code)

    return None


def _create_standby_task(db, app, robot: Robot, robot_code: str) -> dict | None:
    """
    모든 태스크 완료 후 로봇을 standby 위치로 복귀시키는 태스크를 생성하고 발행 정보를 반환한다.

    robot.current_node_id 가 이미 standby이면 이동이 불필요하므로 None을 반환한다.
    """
    current_node = robot.current_node_id
    if current_node is None or current_node == STANDBY_NODE:
        return None

    try:
        path, _ = find_path_without_conflict(
            app.state.graph, app.state.redis,
            robot_code, current_node, STANDBY_NODE,
            t_start=time.time(), speed=_DEFAULT_SPEED,
        )
    except Exception as e:
        logger.warning("[state] standby 경로 계산 실패 | robot=%s error=%s", robot_code, e)
        return None

    order_id = new_order_id()
    standby_task = RobotTask(
        robot_id=robot.id,
        record_id=None,
        task_type="move",
        destination="standby",
        seq=1,
        path=path,
        order_id=order_id,
        order_update_id=0,
    )
    db.add(standby_task)
    db.flush()  # MQTT 발행 전에 task_id가 필요하므로 flush로 ID를 확보한다.

    reserve_path(app.state.redis, robot_code, path, t_start=time.time(), speed=_DEFAULT_SPEED)
    logger.info(
        "[state] standby 복귀 태스크 생성 | robot=%s task_id=%d node=%d→%d",
        robot_code, standby_task.id, current_node, STANDBY_NODE,
    )

    return {
        "task_id":  standby_task.id,
        "order_id": order_id,
        "seq":      1,
        "path":     path,
    }


async def _send_standby_task(app, robot_code: str, info: dict) -> None:
    """standby 복귀 태스크를 VDA5050 Order로 변환해 MQTT로 발행한다."""
    mqtt_client = app.state.mqtt
    header_ids  = app.state.header_ids

    new_hid = next_header_id(header_ids.get(robot_code, -1))
    header_ids[robot_code] = new_hid

    try:
        order = build_order(
            serial_number=robot_code,
            order_id=info["order_id"],
            order_update_id=0,
            header_id=new_hid,
            task_id=info["task_id"],
            task_type="move",
            seq=info["seq"],
            serialized_path=info["path"],
            destination=None,  # standby는 VDA5050 destination 없음
        )
    except Exception as e:
        logger.error(
            "[state→mqtt] standby 태스크 Order 생성 실패 | robot=%s error=%s", robot_code, e
        )
        return

    logger.info(
        "[state→mqtt] standby 복귀 발행 | robot=%s task_id=%d",
        robot_code, info["task_id"],
    )
    await publish_order(mqtt_client, robot_code, order.to_mqtt_payload())
