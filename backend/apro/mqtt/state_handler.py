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

import json
import logging
from datetime import datetime, timezone

from database import SessionLocal
from models.robot import Robot
from models.robot_task import RobotTask
from services.reservation import release_path

logger = logging.getLogger(__name__)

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
    # 대시보드 WebSocket 전송용 좌표. robot 테이블에는 저장하지 않는다.
    # robot.current_node_id 는 move 태스크 완료 시 경로의 마지막 apriltag_id 로 갱신된다.
    agv_position = payload.get("agvPosition") or {}
    pos_x     = agv_position.get("x")
    pos_y     = agv_position.get("y")
    pos_theta = agv_position.get("theta")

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
    db = SessionLocal()
    try:
        _update_robot_status(db, robot_code, robot_status)

        # ackType 에 따라 태스크 상태를 전이한다.
        if ack_task_id is not None:
            if ack_type == "received":
                _mark_task_in_progress(db, ack_task_id)
            elif ack_type == "done":
                _mark_task_done(db, app, robot_code, ack_task_id)

        db.commit()
    except Exception:
        db.rollback()
        logger.exception("[state] DB 업데이트 실패 | robot=%s", robot_code)
    finally:
        db.close()


def _update_robot_status(db, robot_code: str, robot_status: str | None) -> None:
    """
    robotStatus 값을 robot 테이블에 반영한다.

    - 알 수 없는 status 값은 무시한다 (DB Enum 위반 방지).
    - 현재 값과 동일하면 UPDATE를 건너뛴다 (불필요한 쓰기 제거).
    """
    if robot_status not in _VALID_ROBOT_STATUSES:
        # 로봇이 알 수 없는 상태를 보내면 경고만 남기고 DB는 건드리지 않는다.
        logger.warning("[state] 알 수 없는 robotStatus=%s | robot=%s", robot_status, robot_code)
        return

    robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
    if robot is None:
        logger.warning("[state] 미등록 로봇 | robot_code=%s", robot_code)
        return

    if robot.status == robot_status:
        # 이미 동일한 상태이면 UPDATE 불필요
        return

    old_status = robot.status
    robot.status = robot_status
    logger.info("[state] robot.status 업데이트 | robot=%s %s→%s", robot_code, old_status, robot_status)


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


def _mark_task_done(db, app, robot_code: str, task_id: int) -> None:
    """
    로봇이 태스크를 완료했음을 확인(ackType="done")하면 해당 태스크를 done으로 전이한다.

    move 태스크인 경우 추가 처리:
      1. robot.current_node_id 를 경로의 마지막 apriltag_id 로 갱신한다.
         (다음 job 배정 시 출발 노드로 사용)
      2. release_path() 를 호출해 Redis에 등록된 예약을 해제한다.
         (다른 로봇의 경로 계획에 해당 노드들이 다시 사용 가능해진다)
      standby 목적지 move는 주차 슬롯과 무관한 대기 이동이므로 current_node_id 갱신에서 제외한다.
    """
    task = db.query(RobotTask).filter(RobotTask.id == task_id).first()
    if task is None:
        logger.warning("[state] 태스크 없음 | task_id=%s (done ACK)", task_id)
        return

    if task.status == "done":
        # 중복 ACK 방어: 이미 완료된 태스크는 재처리하지 않는다.
        logger.debug("[state] done ACK 무시 (이미 done) | task_id=%s", task_id)
        return

    task.status = "done"
    task.completed_at = datetime.now(timezone.utc)
    logger.info("[state] 태스크 done 전이 | task_id=%s type=%s dest=%s", task_id, task.task_type, task.destination)

    # move 태스크 완료 시 로봇 위치 갱신 및 경로 예약 해제
    if task.task_type == "move" and task.destination != "standby":
        path = task.path  # JSON 컬럼 → list[dict]

        # ── current_node_id 갱신 ───────────────────────────────────────────────
        # 경로의 마지막 노드가 로봇이 최종 도착한 apriltag 위치다.
        if path:
            last_apriltag_id = path[-1]["apriltag_id"]
            robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
            if robot is not None:
                robot.current_node_id = last_apriltag_id
                logger.info(
                    "[state] robot.current_node_id 갱신 | robot=%s node_id=%s",
                    robot_code, last_apriltag_id,
                )

        # ── 경로 예약 해제 ─────────────────────────────────────────────────────
        # reserve_path() 에서 robot_id 로 robot_code(문자열)를 사용하므로 동일하게 전달한다.
        release_path(app.state.redis, robot_code, path)
        logger.info("[state] 경로 예약 해제 완료 | robot=%s task_id=%s", robot_code, task_id)
