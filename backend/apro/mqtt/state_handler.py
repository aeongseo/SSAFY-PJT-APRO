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
from graph.builder import rebuild_graph
from graph.pathfinder import find_path_without_conflict
from models.emergency_log import EmergencyLog
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.robot import Robot
from models.robot_location_log import RobotLocationLog
from models.robot_task import RobotTask
from mqtt.publisher import publish_order
from services.events import (
    emit_location_update_threadsafe,
    emit_robot_status_changed_threadsafe,
    emit_slot_status_changed_threadsafe,
)
from services.status_log import insert_status_log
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

# emergency_log.reason Enum 에 허용되는 값 집합 (DB Enum 과 동기화).
# state 토픽 명세상 errorType 은 이 값들과 1:1 로 일치하도록 약속한다 (snake_case).
# 이 집합에 없는 errorType 은 DB Enum 위반이 되므로 INSERT 하지 않고 경고만 남긴다.
_VALID_EMERGENCY_REASONS = {
    "sensor_error",
    "pair_disconnected",
    "alignment_failed",
    "apriltag_timeout",
    "path_deviation",
    "manual_stop",
}

# errors 배열이 비어 있을 때 자동 해결(resolved_at 갱신) 대상에서 제외할 reason 집합.
# manual_stop 은 운영자가 명시적으로 서버에서 estop 해제 신호를 보내야 풀리는 장애이므로,
# 로봇이 errors 를 빈 배열로 보낸다고 해서 자동 마감하면 안 된다.
# (해제는 별도 API/MQTT 발행 로직에서 resolved_at 을 갱신한다.)
_MANUAL_RESOLVE_REASONS = {
    "manual_stop",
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
    # orderId/orderUpdateId 는 forward-compatible 필드.
    # 현재 로봇 페이로드(vda5050_schemas.py:173) 에는 미포함이라 None 으로 들어온다.
    # 로봇 측 확장 시 자동으로 검증이 활성화된다 (_mark_task_* 내부에서 None 가드).
    ack_order_id         = last_ack.get("orderId")
    ack_order_update_id  = last_ack.get("orderUpdateId")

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
    # lower 태스크 완료 시 발생하는 슬롯 상태 전이 broadcast 정보.
    # _mark_task_done 안의 _apply_parking_lower_transition 이 트랜잭션에서 채운다.
    slot_emit: tuple[int, str, str, int] | None = None
    # leader 변경 시 follower 까지 함께 갱신될 수 있어 리스트로 받는다.
    status_changes: list[tuple[int, str]] = []
    location_inserted: tuple[int, float, float, float] | None = None
    # 이번 메시지에서 새로 발생/해제된 emergency 정보.
    # 트랜잭션 중에는 정보만 수집하고, commit 성공 후 후속 처리(태스크 중단/재할당/복귀)를 실행한다.
    emergency_result: dict = {"new_emergencies": [], "resolved_emergencies": []}
    # emergency 로 인해 이번 트랜잭션에서 cancel 된 태스크 스냅샷.
    # commit 후 release_path() 와 영향 로봇 재할당 단계에서 사용한다.
    cancelled_task_snapshots: list[dict] = []
    try:
        status_changes = _update_robot_status(db, robot_code, robot_status)

        # 상태가 실제로 변경됐다면 시계열 로그에도 한 행 적재 (배치 insert 누적).
        # follower 미러링이 발생했으면 페어 양쪽 각각에 대해 한 행씩 남긴다.
        for sc_robot_id, sc_status in status_changes:
            insert_status_log(
                db,
                robot_id=sc_robot_id,
                status=sc_status,
                task_id=current_task_id,
                at=msg_timestamp,
            )

        # 위치 시계열 로그 적재.
        # robot 등록 여부와 좌표 유효성을 모두 만족할 때만 INSERT 한다.
        location_inserted = _insert_location_log(
            db, robot_code, msg_timestamp, pos_x, pos_y, pos_theta
        )

        # ackType 에 따라 태스크 상태를 전이한다.
        # ack_order_id / ack_order_update_id 가 None 이 아니면 task 의 저장값과 비교해
        # 불일치 시 갱신을 skip 한다 (forward-compat: 로봇 미구현 시 None → 검증 통과).
        if ack_task_id is not None:
            if ack_type == "received":
                _mark_task_in_progress(
                    db, ack_task_id, ack_order_id, ack_order_update_id,
                )
            elif ack_type == "done":
                done_result = _mark_task_done(
                    db, app, robot_code, ack_task_id,
                    ack_order_id, ack_order_update_id,
                )
                if done_result is not None:
                    standby_info = done_result.get("standby")
                    slot_emit = done_result.get("slot_emit")

        # errors 배열을 emergency_log 테이블에 반영한다.
        # - FATAL 항목이 있으면 INSERT
        # - errors 가 빈 배열이면 미해결 로그를 자동 해결 (manual_stop 제외)
        # 같은 트랜잭션에 묶여 있어 위 작업이 롤백되면 함께 롤백된다.
        emergency_result = _handle_errors(db, robot_code, errors, msg_timestamp)

        # 신규 emergency 가 감지되면 같은 트랜잭션 안에서 진행/대기 태스크를 cancel.
        # emergency_log INSERT 와 task cancel 이 원자적으로 함께 반영되도록 commit 이전에 수행한다.
        if emergency_result["new_emergencies"]:
            cancelled_task_snapshots = _cancel_active_tasks_on_emergency(
                db, robot_code, msg_timestamp,
            )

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

    for rid, new_status in status_changes:
        emit_robot_status_changed_threadsafe(app, rid, new_status, current_task_id)

    # lower 태스크 완료로 인한 슬롯 상태 전이 broadcast.
    # 트랜잭션 commit 성공 후에만 발행해, 롤백 시 잘못된 push 가 나가는 것을 막는다.
    if slot_emit is not None:
        s_id, s_code, s_status, rec_id = slot_emit
        emit_slot_status_changed_threadsafe(app, s_id, s_code, s_status, rec_id)
        # 점유 상태가 바뀌었으니 그래프를 다시 빌드해 _block_occupied_slots 결과를
        # 최신 DB 상태와 동기화한다. 실패해도 기존 그래프가 유지돼 안전.
        rebuild_graph(app)

    # ── emergency 발생/해제 감지 로그 ───────────────────────────────────
    # 사이클 요약 로그용 카운터. 처리 끝에 한 줄로 모아 찍는다.
    affected_codes: list[str] = []
    resumed_records: list[tuple[str, int]] = []
    recovery_action: str = "none"  # "resume" | "standby" | "none"

    for ev in emergency_result["new_emergencies"]:
        # 발생/해제 로그를 emergency_log_id 로 짝지어 grep 할 수 있게 incident id 노출.
        logger.warning(
            "[state→emergency] 신규 발생 감지 | incident=%s robot=%s reason=%s task_id=%s cancelled=%d",
            ev.get("emergency_log_id"), robot_code, ev["reason"], ev["task_id"],
            len(cancelled_task_snapshots),
        )
    for ev in emergency_result["resolved_emergencies"]:
        logger.info(
            "[state→emergency] 해제 감지 | robot=%s reason=%s log_id=%s",
            robot_code, ev["reason"], ev["emergency_log_id"],
        )

    # ── emergency 해제 시 원래 작업 재개 (없으면 standby fallback) ─────────────
    # 우선순위:
    #   1) cancel 됐던 record 중 아직 활성 단계(assigned/retrieve_requested) 인 것을
    #      동일 로봇 큐 앞단에 다시 넣어 원래 하던 일을 이어서 처리한다.
    #      dispatcher 가 _assign_entry/_assign_exit 에서 경로를 재계산하므로
    #      여기서 별도의 path 재계산은 필요 없다.
    #   2) 재개할 작업이 하나도 없을 때만 standby 복귀를 fallback 으로 발행한다.
    if emergency_result["resolved_emergencies"]:
        resume_plan = _resume_original_work_after_recovery(app, robot_code)

        if resume_plan:
            recovery_action = "resume"
            resumed_records = list(resume_plan)
            rqm = app.state.robot_queue_manager
            loop = app.state.loop
            for kind, rec_id in resume_plan:
                coro = (
                    rqm.enqueue_front_entry(robot_code, rec_id)
                    if kind == "entry"
                    else rqm.enqueue_front_exit(robot_code, rec_id)
                )
                asyncio.run_coroutine_threadsafe(coro, loop)
                logger.warning(
                    "[state→emergency] 복구 후 원래 작업 재개 큐잉 | robot=%s kind=%s record_id=%d",
                    robot_code, kind, rec_id,
                )
        else:
            # 재개할 잔여 작업이 없을 때만 standby 로 보낸다.
            standby_after_recovery = _try_return_to_standby(app, robot_code)
            if standby_after_recovery is not None:
                loop = getattr(app.state, "loop", None)
                if loop is not None and loop.is_running():
                    asyncio.run_coroutine_threadsafe(
                        _send_standby_task(app, robot_code, standby_after_recovery),
                        loop,
                    )
                    recovery_action = "standby"
                    logger.info(
                        "[state→emergency] 복구 후 standby 복귀 발행 | robot=%s task_id=%d",
                        robot_code, standby_after_recovery["task_id"],
                    )

    # ── cancel 된 move 태스크의 Redis 예약 해제 ────────────────────────
    # cancel 만으로는 Redis 예약이 남아 다른 로봇의 경로 계획에 충돌로 잡힌다.
    # commit 성공 이후에 호출해야 "DB 미반영 / 예약만 해제" 분기를 막을 수 있다.
    # release_path() 는 동일 robot 의 예약만 제거하므로 중복 호출에도 안전(no-op).
    if cancelled_task_snapshots:
        redis_client = app.state.redis
        for snap in cancelled_task_snapshots:
            # lift/lower 는 path 가 None → release_path 내부 for 루프에서 TypeError 발생하므로 건너뛴다.
            if snap["task_type"] != "move" or not snap["path"]:
                continue
            release_path(redis_client, robot_code, snap["path"])
            logger.info(
                "[state→emergency] 경로 예약 해제 | robot=%s task_id=%d nodes=%d",
                robot_code, snap["task_id"], len(snap["path"]),
            )

        # ── 영향받는 다른 로봇 식별 ────────────────────────────────────
        # 장애 로봇의 path 와 노드가 겹치는 활성 move 태스크 보유 로봇을 찾는다.
        # 식별은 commit 후 SELECT 만 수행하므로 새 세션을 열어 lifecycle 을 분리한다.
        ident_db = SessionLocal()
        try:
            affected_robots = _identify_affected_robots(
                ident_db, robot_code, cancelled_task_snapshots,
            )
        finally:
            ident_db.close()

        if affected_robots:
            affected_codes = list(affected_robots)
            logger.warning(
                "[state→emergency] 영향 로봇 식별 | failed=%s affected=%s",
                robot_code, affected_robots,
            )
            # ── 영향 로봇 재할당 (cancel + 예약 해제 + 큐 앞단 삽입) ──
            # dispatcher 가 큐에서 다시 꺼낼 때 _assign_entry/_assign_exit 가
            # find_path_without_conflict 로 최신 예약 상태 기반 경로를 재계산하므로
            # 여기서 직접 경로를 계산할 필요는 없다 — 재진입만 시켜 두면 된다.
            rqm = getattr(app.state, "robot_queue_manager", None)
            loop = getattr(app.state, "loop", None)
            for affected_code in affected_robots:
                plan = _reassign_affected_robot(app, affected_code, msg_timestamp)
                if not plan or rqm is None or loop is None or not loop.is_running():
                    continue
                for kind, rec_id in plan:
                    coro = (
                        rqm.enqueue_front_entry(affected_code, rec_id)
                        if kind == "entry"
                        else rqm.enqueue_front_exit(affected_code, rec_id)
                    )
                    asyncio.run_coroutine_threadsafe(coro, loop)
                    logger.warning(
                        "[state→emergency] 영향 로봇 재큐잉(앞단) | robot=%s kind=%s record_id=%d",
                        affected_code, kind, rec_id,
                    )
        else:
            logger.info(
                "[state→emergency] 영향 로봇 없음 | failed=%s",
                robot_code,
            )

    # ── emergency 사이클 요약 로그 ──────────────────────────────────────
    # 한 state 메시지로 어떤 emergency 처리가 발생했는지 한 줄로 모아 남긴다.
    # incident_id 로 발생/해제/요약을 grep 으로 연결할 수 있어 운영 시 추적이 쉬워진다.
    # emergency 활동이 전혀 없었던 메시지에는 찍지 않는다 (대다수 트래픽).
    if emergency_result["new_emergencies"] or emergency_result["resolved_emergencies"]:
        new_ids      = [e.get("emergency_log_id") for e in emergency_result["new_emergencies"]]
        resolved_ids = [e["emergency_log_id"]    for e in emergency_result["resolved_emergencies"]]
        logger.warning(
            "[state→emergency] 사이클 요약 | robot=%s new_ids=%s resolved_ids=%s "
            "cancelled=%d affected=%s resumed=%s recovery=%s",
            robot_code,
            new_ids,
            resolved_ids,
            len(cancelled_task_snapshots),
            affected_codes,
            resumed_records,
            recovery_action,
        )

    # DB 커밋 후 standby 태스크를 비동기로 발행한다.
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


def _update_robot_status(db, robot_code: str, robot_status: str | None) -> list[tuple[int, str]]:
    """
    robotStatus 값을 robot 테이블에 반영한다.

    - 알 수 없는 status 값은 무시한다 (DB Enum 위반 방지).
    - 현재 값과 동일하면 UPDATE를 건너뛴다 (불필요한 쓰기 제거).
    - follower 페어 미러링:
        펌웨어 구조상 follower 는 자기 state machine 이 없어 mqtt_bridge 가 robotStatus="idle"
        만 계속 발행한다 (시뮬·실로봇 공통). 따라서 follower 가 보낸 status 는 무시하고,
        leader status 가 변할 때 같은 트랜잭션에서 페어 follower 도 동일 값으로 갱신해
        FE 마커가 leader 와 함께 색이 바뀌도록 한다.

    Returns:
        이번 호출로 status 가 실제 변경된 (robot_id, new_status) 리스트.
        leader+follower 둘 다 바뀌면 2개, 안 바뀌면 빈 리스트.
    """
    if robot_status not in _VALID_ROBOT_STATUSES:
        # 로봇이 알 수 없는 상태를 보내면 경고만 남기고 DB는 건드리지 않는다.
        logger.warning("[state] 알 수 없는 robotStatus=%s | robot=%s", robot_status, robot_code)
        return []

    robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
    if robot is None:
        logger.warning("[state] 미등록 로봇 | robot_code=%s", robot_code)
        return []

    # follower 가 직접 보낸 status 는 신뢰하지 않는다 (위 docstring 참고).
    # leader 가 다음 state 메시지에서 페어 양쪽을 같이 갱신하므로 무시해도 안전.
    if robot.robot_role == "follower":
        logger.debug(
            "[state] follower 자체 status 무시 | robot=%s reported=%s",
            robot_code, robot_status,
        )
        return []

    changes: list[tuple[int, str]] = []

    if robot.status != robot_status:
        old_status = robot.status
        robot.status = robot_status
        logger.info("[state] robot.status 업데이트 | robot=%s %s→%s", robot_code, old_status, robot_status)
        changes.append((robot.id, robot_status))

    # leader 변경분을 페어 follower 에도 미러링.
    # robot.pair 는 자기참조 relationship — pair_id 가 NULL 이면 None.
    pair = robot.pair
    if pair is not None and pair.status != robot_status:
        old_pair_status = pair.status
        pair.status = robot_status
        logger.info(
            "[state] follower mirror | robot=%s(leader) → robot=%s(follower) %s→%s",
            robot_code, pair.robot_code, old_pair_status, robot_status,
        )
        changes.append((pair.id, robot_status))

    return changes


def _extract_task_id_from_references(error_references: list[dict] | None) -> int | None:
    """
    VDA5050 errors[].errorReferences 배열에서 taskId 값을 추출한다.

    VDA5050 표준 구조:
      errorReferences = [
        { "referenceKey": "taskId", "referenceValue": "3" },
        { "referenceKey": "nodeId", "referenceValue": "7" },
        ...
      ]
    referenceValue 는 표준상 String 이므로 int 로 변환한다. 변환 실패 시 None.
    """
    if not error_references:
        return None
    for ref in error_references:
        if ref.get("referenceKey") == "taskId":
            raw = ref.get("referenceValue")
            if raw is None:
                return None
            try:
                return int(raw)
            except (TypeError, ValueError):
                logger.warning(
                    "[state] errorReferences.taskId 정수 변환 실패 | value=%s", raw
                )
                return None
    return None


def _handle_errors(
    db,
    robot_code: str,
    errors: list[dict],
    msg_time: datetime,
) -> dict:
    """
    state 페이로드의 errors 배열을 emergency_log 테이블에 반영한다.

    VDA5050 표준 errors[] 구조:
      errorType        (String, required)   — DB emergency_reason Enum 값과 동일 (snake_case)
      errorLevel       (String, required)   — WARNING | FATAL
      errorDescription (String, optional)   — 사람이 읽을 수 있는 상세 설명
      errorReferences  (Array,  optional)   — [{referenceKey, referenceValue}] 컨텍스트 참조
                                              taskId 는 여기서 추출한다.

    동작 규칙:
      1) errors 가 비어 있으면 → 해당 로봇의 미해결(resolved_at IS NULL) 로그들의
         resolved_at 을 메시지 timestamp 로 자동 갱신한다. (장애 자동 해소)
      2) errorLevel 이 "FATAL" 인 항목만 emergency_log 에 INSERT 한다.
         WARNING 등 다른 레벨은 로그에만 남기고 DB에는 기록하지 않는다.
      3) errorType 이 DB Enum(_VALID_EMERGENCY_REASONS) 에 없으면 INSERT 하지 않는다.
      4) 동일 robot/reason 의 미해결(resolved_at IS NULL) 로그가 이미 존재하면
         중복 INSERT 하지 않는다. (state 토픽이 1초에 여러 번 들어와도 단일 인시던트로 유지)

    Returns:
        {
          "new_emergencies":      [{"reason", "task_id", "description"}, ...],
          "resolved_emergencies": [{"reason", "emergency_log_id"}, ...],
        }
        이번 메시지에서 새로 발생/해제된 emergency 만 담는다.
        후속 단계(태스크 중단/재할당/정상 복귀)의 트리거로 사용한다.
        DB 커밋 성공 후에만 실제 후속 처리를 수행해야 한다.
    """
    # 이번 메시지로 인해 새로 추가/해제된 emergency 를 caller 에게 알리기 위한 결과 컨테이너.
    # 트랜잭션 중에는 정보만 모으고, commit 성공 후 외부 부수효과(재할당)에 활용한다.
    result: dict = {"new_emergencies": [], "resolved_emergencies": []}

    robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
    if robot is None:
        # 미등록 로봇의 에러는 FK 위반 회피를 위해 건너뛴다.
        return result

    # ── (1) errors 비어있음 → 미해결 로그 자동 해결 ────────────────────────────
    # 로봇이 더 이상 에러를 보고하지 않는다 = 장애가 해소됐다고 간주한다.
    # 다만 manual_stop 처럼 서버 명시 해제가 필요한 reason 은 자동 마감 대상에서 제외한다.
    if not errors:
        base_filter = (
            db.query(EmergencyLog)
            .filter(
                EmergencyLog.robot_id == robot.id,
                EmergencyLog.resolved_at.is_(None),
                EmergencyLog.reason.notin_(_MANUAL_RESOLVE_REASONS),
            )
        )
        # 로그용으로 해결 대상 id·reason 만 조회 후 bulk UPDATE.
        # 건당 UPDATE 대신 단일 쿼리로 처리해 state 메시지 빈도에 독립적이다.
        resolved_rows = base_filter.with_entities(
            EmergencyLog.id, EmergencyLog.reason
        ).all()
        if resolved_rows:
            base_filter.update(
                {"resolved_at": msg_time},
                synchronize_session=False,
            )
            for log_id, reason in resolved_rows:
                logger.info(
                    "[state] emergency_log 자동 해결 | id=%d robot=%s reason=%s",
                    log_id, robot_code, reason,
                )
                # emergency 해제를 caller 에게 통지 (정상 흐름 복귀 트리거).
                result["resolved_emergencies"].append({
                    "reason": reason,
                    "emergency_log_id": log_id,
                })
        return result

    for err in errors:
        error_level       = err.get("errorLevel")
        error_type        = err.get("errorType")
        error_description = err.get("errorDescription")
        # VDA5050 표준에 따라 taskId 는 errorReferences 배열에서 추출한다.
        err_task_id       = _extract_task_id_from_references(err.get("errorReferences"))

        if error_level != "FATAL":
            # WARNING 등은 알림만 남기고 DB에는 기록하지 않는다.
            logger.info(
                "[state] 비FATAL 에러 무시 | robot=%s level=%s type=%s desc=%s",
                robot_code, error_level, error_type, error_description,
            )
            continue

        # errorType 이 DB Enum 값과 일치하지 않으면 INSERT 하지 않는다.
        if error_type not in _VALID_EMERGENCY_REASONS:
            logger.warning(
                "[state] 알 수 없는 errorType (DB Enum 불일치) | robot=%s type=%s desc=%s",
                robot_code, error_type, error_description,
            )
            continue

        # 동일 robot/reason 의 미해결 로그가 있으면 중복 INSERT 방지
        existing = (
            db.query(EmergencyLog)
            .filter(
                EmergencyLog.robot_id == robot.id,
                EmergencyLog.reason == error_type,
                EmergencyLog.resolved_at.is_(None),
            )
            .first()
        )
        if existing is not None:
            logger.debug(
                "[state] emergency_log 중복 무시 | robot=%s reason=%s id=%d",
                robot_code, error_type, existing.id,
            )
            continue

        log = EmergencyLog(
            robot_id=robot.id,
            task_id=err_task_id,           # errorReferences 에서 추출한 taskId (없으면 NULL)
            reason=error_type,             # errorType 을 그대로 Enum 값으로 사용
            description=error_description, # 사람이 읽을 수 있는 설명 (없으면 NULL)
            occurred_at=msg_time,
        )
        db.add(log)
        # 발생/해제 로그를 동일 emergency_log_id 로 짝지어 grep 할 수 있도록
        # flush 로 PK 를 확보해 result 에 함께 담는다. flush 는 같은 트랜잭션에 머무르므로
        # 외부 효과 없이 ID 만 채워진다 (commit 은 caller 에서 수행).
        db.flush()
        logger.warning(
            "[state] emergency_log INSERT | id=%d robot=%s reason=%s task_id=%s desc=%s",
            log.id, robot_code, error_type, err_task_id, error_description,
        )
        # 신규 FATAL emergency 발생을 caller 에게 통지.
        # 같은 reason 의 미해결 로그가 이미 있던 경우는 continue 로 건너뛰어
        # 이 지점에 도달하지 않으므로, 여기 담기는 항목은 "이번 메시지로 새로 발생한" 인시던트만 포함된다.
        result["new_emergencies"].append({
            "emergency_log_id": log.id,
            "reason":      error_type,
            "task_id":     err_task_id,
            "description": error_description,
        })

    return result


def _resume_original_work_after_recovery(app, robot_code: str) -> list[tuple[str, int]]:
    """
    emergency 해제 시 원래 하던 입차/출차 작업을 재개한다.

    cancel 은 robot_task.status 만 'cancelled' 로 바꿀 뿐 parking_record 의 상태
    (assigned / retrieve_requested) 는 그대로 살아 있다.
    → 그 record 를 다시 동일 로봇의 큐 앞단에 넣으면 dispatcher 가 다음 tick 에서
       _assign_entry/_assign_exit 를 통해 경로를 새로 계산해 재발행한다.

    재개 대상 판정:
      - 이 로봇과 연결된 RobotTask 의 record_id 중
      - parking_record.parking_status 가 'assigned' 또는 'retrieve_requested'
      - 해당 record 에 현재 pending/in_progress 태스크가 하나도 없음
        (이미 어떤 흐름으로든 활성 태스크가 다시 생겼다면 중복 큐잉 방지)

    Returns:
        실제로 큐에 넣은 (task_kind, record_id) 리스트. 비어 있으면 재개할 작업 없음.
    """
    rqm = getattr(app.state, "robot_queue_manager", None)
    loop = getattr(app.state, "loop", None)
    if rqm is None or loop is None or not loop.is_running():
        return []

    db = SessionLocal()
    try:
        robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
        if robot is None:
            return []

        # 이 로봇이 한 번이라도 잡고 있던 record_id 집합 (cancel 된 것 포함)
        candidate_record_ids = {
            rid for (rid,) in (
                db.query(RobotTask.record_id)
                .filter(
                    RobotTask.robot_id == robot.id,
                    RobotTask.record_id.isnot(None),
                )
                .distinct()
                .all()
            )
        }
        if not candidate_record_ids:
            return []

        # 활성 단계에 있는 record 만 추림
        records = (
            db.query(ParkingRecord)
            .filter(
                ParkingRecord.id.in_(candidate_record_ids),
                ParkingRecord.parking_status.in_(["assigned", "retrieve_requested"]),
            )
            .all()
        )
        if not records:
            return []

        plan: list[tuple[str, int]] = []
        for rec in records:
            # 활성 태스크가 이미 있는 record 는 건너뛴다 (멱등성).
            has_active = (
                db.query(RobotTask)
                .filter(
                    RobotTask.record_id == rec.id,
                    RobotTask.status.in_(["pending", "in_progress"]),
                )
                .first()
                is not None
            )
            if has_active:
                logger.info(
                    "[state→emergency] 재개 건너뜀 (활성 태스크 존재) | record_id=%d",
                    rec.id,
                )
                continue

            kind = "entry" if rec.parking_status == "assigned" else "exit"
            plan.append((kind, rec.id))
        return plan
    finally:
        db.close()


def _try_return_to_standby(app, robot_code: str) -> dict | None:
    """
    emergency 해제 후 장애 로봇이 idle 자리에서 멈춰 있지 않도록
    standby 복귀 move 태스크를 만들어 반환한다.

    조건:
      - 해당 로봇에 pending/in_progress 태스크가 0개 (cancel 결과로 보통 성립)
      - robot.current_node_id 가 설정돼 있고 STANDBY_NODE 가 아님
    위 조건이 모두 만족할 때만 _create_standby_task 를 위임 호출한다.
    경로 계산 실패 등 내부 예외는 _create_standby_task 가 None 으로 흡수한다.

    Returns:
        발행 정보 dict (task_id/order_id/seq/path) 또는 None.
    """
    db = SessionLocal()
    try:
        robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
        if robot is None:
            return None

        # cancel 직후라 보통 0 이지만, 장애 해제와 같은 메시지에서 새 ack 가 도착해
        # 다른 태스크가 살아 있는 변칙 케이스를 막기 위해 확인한다.
        active = (
            db.query(RobotTask)
            .filter(
                RobotTask.robot_id == robot.id,
                RobotTask.status.in_(["pending", "in_progress"]),
            )
            .count()
        )
        if active > 0:
            return None

        info = _create_standby_task(db, app, robot, robot_code)
        if info is None:
            # current_node_id 가 None / STANDBY 이거나 경로 계산 실패. 모두 정상 흐름.
            db.rollback()
            return None

        db.commit()
        return info
    except Exception:
        db.rollback()
        logger.exception("[state→emergency] standby 복귀 태스크 생성 실패 | robot=%s", robot_code)
        return None
    finally:
        db.close()


def _reassign_affected_robot(
    app,
    affected_robot_code: str,
    at: datetime,
) -> list[tuple[str, int]]:
    """
    영향 로봇 한 대의 활성 태스크를 cancel + 예약 해제하고,
    재배정을 위해 (task_type, record_id) 리스트를 반환한다.

    동작 순서:
      1. 새 세션에서 해당 로봇의 pending/in_progress 태스크를 cancel (Step 2 헬퍼 재사용).
      2. cancel 된 move 태스크의 Redis 예약을 release_path 로 해제 (Step 3 와 동일 패턴).
      3. cancel 된 태스크가 가리키는 parking_record 들의 parking_status 로
         "이 record 를 다시 entry 로 넣을지 / exit 로 넣을지" 분류한다.

    Why parking_status 기반 분류:
      RobotTask 만으로는 "원래 입차였는지 출차였는지" 단정이 어렵다 (entry/exit 둘 다
      destination 으로 'slot' 을 가진 move 태스크가 있음). parking_record 의 상태가
      도메인상 단일 권위(SoT).

    Returns:
        [(task_kind, record_id), ...]  task_kind ∈ {"entry","exit"}
        활성 태스크가 없거나 분류 불가한 record 만 있으면 빈 리스트.
    """
    db = SessionLocal()
    cancelled: list[dict] = []
    try:
        cancelled = _cancel_active_tasks_on_emergency(db, affected_robot_code, at)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception(
            "[state→emergency] 영향 로봇 cancel 실패 | robot=%s", affected_robot_code,
        )
        return []
    finally:
        db.close()

    if not cancelled:
        return []

    # 예약 해제 (Step 3 와 동일 가드).
    redis_client = app.state.redis
    for snap in cancelled:
        if snap["task_type"] != "move" or not snap["path"]:
            continue
        release_path(redis_client, affected_robot_code, snap["path"])
        logger.info(
            "[state→emergency] 영향 로봇 경로 예약 해제 | robot=%s task_id=%d",
            affected_robot_code, snap["task_id"],
        )

    # record_id → task_kind 분류. 한 record 의 4개 태스크 중 어느 하나라도 cancel 됐다면
    # 그 record 는 다시 큐에 1번만 등록되면 된다 (set 으로 중복 제거).
    record_ids = {snap["record_id"] for snap in cancelled if snap["record_id"] is not None}
    if not record_ids:
        return []

    classify_db = SessionLocal()
    try:
        records = (
            classify_db.query(ParkingRecord)
            .filter(ParkingRecord.id.in_(record_ids))
            .all()
        )
        plan: list[tuple[str, int]] = []
        for rec in records:
            if rec.parking_status == "assigned":
                plan.append(("entry", rec.id))
            elif rec.parking_status == "retrieve_requested":
                plan.append(("exit", rec.id))
            else:
                # parked/retrieved/unassigned → 활성 흐름 없음. 재할당 대상 아님.
                logger.info(
                    "[state→emergency] 재할당 제외 (parking_status=%s) | record_id=%d",
                    rec.parking_status, rec.id,
                )
        return plan
    finally:
        classify_db.close()


def _identify_affected_robots(
    db,
    failed_robot_code: str,
    cancelled_snapshots: list[dict],
) -> list[str]:
    """
    장애 로봇의 cancel 된 move 경로와 노드가 겹치는 다른 로봇을 식별한다.

    "영향받음" 기준:
      - 장애 로봇이 아닌 다른 로봇
      - pending 또는 in_progress 상태의 move 태스크를 보유
      - 그 태스크 path 의 apriltag_id 집합이 장애 로봇의 cancel 된 path 노드 집합과
        하나라도 교집합을 가짐

    Why path 교집합인가:
      장애 로봇이 점유하려던 코리도를 함께 쓰던 로봇은 (a) 예약이 풀린 뒤 더 짧은
      경로가 가능하거나, (b) 장애 로봇이 물리적으로 멈춰선 노드를 우회해야 한다.
      어느 쪽이든 path 가 겹치는 로봇이 재계산 후보다.

    Returns:
        영향받는 다른 로봇의 robot_code 리스트 (중복 없음).
        cancel 된 move 경로가 없거나 겹치는 로봇이 없으면 빈 리스트.
    """
    # 장애 로봇이 점유하려던 노드 집합. move 가 아닌 항목 / path 없는 항목은 제외.
    failed_nodes: set[int] = set()
    for snap in cancelled_snapshots:
        if snap["task_type"] != "move" or not snap["path"]:
            continue
        for node in snap["path"]:
            failed_nodes.add(node["apriltag_id"])

    if not failed_nodes:
        return []

    # 다른 로봇의 활성 move 태스크 후보를 모두 가져온 뒤, Python 측에서 경로 교집합 판정.
    # path 가 JSON 컬럼이라 DB 단에서 노드 검색이 까다로워 in-memory 필터링을 택한다.
    # 활성 태스크 규모는 로봇 수 × 4 정도이므로 비용은 무시 가능.
    failed_robot = (
        db.query(Robot).filter(Robot.robot_code == failed_robot_code).first()
    )
    if failed_robot is None:
        return []

    candidate_tasks = (
        db.query(RobotTask)
        .filter(
            RobotTask.robot_id != failed_robot.id,
            RobotTask.task_type == "move",
            RobotTask.status.in_(["pending", "in_progress"]),
            RobotTask.path.isnot(None),
        )
        .all()
    )

    affected: dict[int, str] = {}
    for task in candidate_tasks:
        path_nodes = {n["apriltag_id"] for n in (task.path or [])}
        if path_nodes & failed_nodes:
            # robot_id 별로 한 번만 등록. robot_code 는 추가 조회 필요.
            if task.robot_id not in affected:
                robot = db.query(Robot).filter(Robot.id == task.robot_id).first()
                if robot is not None:
                    affected[task.robot_id] = robot.robot_code

    return list(affected.values())


def _cancel_active_tasks_on_emergency(
    db,
    robot_code: str,
    at: datetime,
) -> list[dict]:
    """
    emergency 발생 시 해당 로봇의 진행 중/대기 중 태스크를 모두 cancel 한다.

    동작 규칙:
      - 대상: `pending` 또는 `in_progress` 상태의 RobotTask (해당 robot_code).
      - status → 'cancelled', completed_at → 메시지 timestamp.
      - server-only cancel: 로봇에 cancelOrder/instantAction 등 회수 명령을 보내지 않는다.
        (이슈 251 정책 — 로봇은 이미 estop 으로 멈춰 있으므로 서버 측 추적만 중단)
      - 이미 종료된 태스크(done/cancelled)는 건드리지 않는다.

    Returns:
        cancel 된 태스크의 정보 리스트.
        다음 단계(release_path / 재할당)에서 사용하기 위해 path 까지 함께 반환한다.
        형식: [{"task_id", "task_type", "destination", "record_id", "path"}, ...]
    """
    robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
    if robot is None:
        return []

    # status_log/order 추적용으로 cancel 직전 스냅샷을 먼저 확보한다.
    # 같은 트랜잭션 안에서 UPDATE 후 SELECT 하면 SQLAlchemy identity map 영향으로
    # 직관과 다른 결과가 나올 수 있어 SELECT → UPDATE 순서로 처리한다.
    targets = (
        db.query(RobotTask)
        .filter(
            RobotTask.robot_id == robot.id,
            RobotTask.status.in_(["pending", "in_progress"]),
        )
        .order_by(RobotTask.id.asc())
        .all()
    )
    if not targets:
        return []

    snapshots: list[dict] = []
    for task in targets:
        snapshots.append({
            "task_id":     task.id,
            "task_type":   task.task_type,
            "destination": task.destination,
            "record_id":   task.record_id,
            "path":        task.path,
        })
        task.status       = "cancelled"
        task.completed_at = at
        logger.warning(
            "[state→emergency] 태스크 cancel | robot=%s task_id=%d type=%s seq=%s",
            robot_code, task.id, task.task_type, task.seq,
        )

    return snapshots


def _mark_task_in_progress(
    db,
    task_id: int,
    ack_order_id: str | None = None,
    ack_order_update_id: int | None = None,
) -> None:
    """
    로봇이 태스크를 수신했음을 확인(ackType="received")하면 해당 태스크를 in_progress로 전이한다.

    - pending → in_progress 만 허용한다. 이미 in_progress 이면 중복 ACK이므로 무시.
    - started_at 을 현재 시각으로 기록해 소요 시간 추적에 활용한다.
    - ack_order_id / ack_order_update_id 가 모두 제공되면 task 의 저장값과 비교해
      불일치 시 갱신을 skip 한다 (재발행 시 stale ack 방어).
      None 이면 (로봇 미구현 시) 기존 동작대로 task_id 만으로 진행한다.
    """
    task = db.query(RobotTask).filter(RobotTask.id == task_id).first()
    if task is None:
        logger.warning("[state] 태스크 없음 | task_id=%s (received ACK)", task_id)
        return

    if not _ack_order_matches(task, ack_order_id, ack_order_update_id, ack_kind="received"):
        return

    if task.status != "pending":
        # 동일 ACK이 여러 번 올 수 있으므로 이미 전이된 경우는 조용히 무시한다.
        logger.debug("[state] received ACK 무시 (이미 %s) | task_id=%s", task.status, task_id)
        return

    task.status = "in_progress"
    task.started_at = datetime.now(timezone.utc)
    logger.info(
        "[state] 태스크 in_progress 전이 | task_id=%s order=(%s,%s)",
        task_id, task.order_id, task.order_update_id,
    )


def _ack_order_matches(
    task,
    ack_order_id: str | None,
    ack_order_update_id: int | None,
    ack_kind: str,
) -> bool:
    """
    ack 페이로드의 (orderId, orderUpdateId) 가 task 저장값과 일치하는지 검증한다.

    forward-compat: 둘 중 하나라도 None 이면 (로봇 미구현) 검증 생략하고 True 반환.
    둘 다 제공됐는데 불일치하면 경고 로그 + False (호출자가 갱신 skip).
    """
    if ack_order_id is None or ack_order_update_id is None:
        return True
    if task.order_id == ack_order_id and task.order_update_id == ack_order_update_id:
        return True
    logger.warning(
        "[state] order 매칭 불일치 — %s ACK 갱신 skip | task_id=%s "
        "expected=(%s,%s) got=(%s,%s)",
        ack_kind, task.id,
        task.order_id, task.order_update_id,
        ack_order_id, ack_order_update_id,
    )
    return False


def _mark_task_done(
    db,
    app,
    robot_code: str,
    task_id: int,
    ack_order_id: str | None = None,
    ack_order_update_id: int | None = None,
) -> dict | None:
    """
    로봇이 태스크를 완료했음을 확인(ackType="done")하면 해당 태스크를 done으로 전이한다.

    move 태스크인 경우 추가 처리:
      1. robot.current_node_id 를 경로의 마지막 apriltag_id 로 갱신한다.
         (다음 job 배정 시 출발 노드로 사용)
      2. release_path() 를 호출해 Redis에 등록된 예약을 해제한다.
         (다른 로봇의 경로 계획에 해당 노드들이 다시 사용 가능해진다)
      standby 목적지 move는 주차 슬롯과 무관한 대기 이동이므로 current_node_id 갱신에서 제외한다.

    lower 태스크 완료 시 parking_record / parking_slot 상태를 입출차 흐름의
    종결에 맞춰 전이한다 (_apply_parking_lower_transition 참고).

    모든 태스크 완료 후 다음 잡이 없으면 standby 복귀 태스크를 생성한다.

    Returns:
        후속 처리에 필요한 부수효과 정보를 담은 dict.
            - "standby":   standby 복귀 발행 정보 dict 또는 None
            - "slot_emit": (slot_id, slot_code, status, record_id) tuple 또는 None
                           commit 후 WebSocket 으로 broadcast 할 슬롯 상태 변경.
        중복 ACK 등으로 처리할 게 없으면 None.
    """
    task = db.query(RobotTask).filter(RobotTask.id == task_id).first()
    if task is None:
        logger.warning("[state] 태스크 없음 | task_id=%s (done ACK)", task_id)
        return None

    if not _ack_order_matches(task, ack_order_id, ack_order_update_id, ack_kind="done"):
        return None

    if task.status == "done":
        # 중복 ACK 방어: 이미 완료된 태스크는 재처리하지 않는다.
        logger.debug("[state] done ACK 무시 (이미 done) | task_id=%s", task_id)
        return None

    task.status = "done"
    task.completed_at = datetime.now(timezone.utc)
    logger.info(
        "[state] 태스크 done 전이 | task_id=%s type=%s dest=%s order=(%s,%s)",
        task_id, task.task_type, task.destination,
        task.order_id, task.order_update_id,
    )

    # ── done ACK 누락 backfill ──────────────────────────────────────────────
    # VDA5050 state 의 lastAck 필드는 1Hz 샘플링 사이에 다음 task 의 RECEIVED 로
    # 즉시 overwrite 되므로, 빠른 task 전환에서 중간 done ACK 가 broker 로 발행되기
    # 전에 사라질 수 있다 (예: 4-task 배치에서 lift 가 0.6초 만에 끝나는 경우).
    # 로봇은 같은 batch 안에서 task 를 직렬 실행하므로, seq=N 의 done ACK 가
    # 도착했다는 사실은 같은 (robot_id, record_id) batch 의 seq<N 인 모든 task 도
    # 이미 done 임을 의미한다. 이 갭을 묵시적으로 채워 부작용까지 같은 헬퍼로
    # 일관 적용한다. standby (record_id=None) 는 단일 task 라 backfill 대상 없음.
    robot: "Robot | None" = None
    slot_emit: tuple[int, str, str, int] | None = None

    if task.record_id is not None and task.seq is not None:
        backfilled = (
            db.query(RobotTask)
            .filter(
                RobotTask.robot_id == task.robot_id,
                RobotTask.record_id == task.record_id,
                RobotTask.seq < task.seq,
                RobotTask.status.in_(["pending", "in_progress"]),
            )
            .order_by(RobotTask.seq.asc())
            .all()
        )
        for prev in backfilled:
            prev.status = "done"
            prev.completed_at = task.completed_at
            logger.warning(
                "[state] done ACK 누락 backfill | task_id=%d seq=%d type=%s "
                "(trigger=task_id=%d seq=%d)",
                prev.id, prev.seq, prev.task_type, task.id, task.seq,
            )
            prev_robot, prev_slot_emit = _apply_task_side_effects(db, app, robot_code, prev)
            if prev_robot is not None:
                robot = prev_robot
            if prev_slot_emit is not None:
                slot_emit = prev_slot_emit

    trig_robot, trig_slot_emit = _apply_task_side_effects(db, app, robot_code, task)
    if trig_robot is not None:
        robot = trig_robot
    if trig_slot_emit is not None:
        slot_emit = trig_slot_emit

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
    standby_info: dict | None = None
    if pending_count == 0:
        if robot is None:
            robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
        if robot is not None:
            standby_info = _create_standby_task(db, app, robot, robot_code)

    if standby_info is None and slot_emit is None:
        return None
    return {"standby": standby_info, "slot_emit": slot_emit}


def _apply_task_side_effects(
    db,
    app,
    robot_code: str,
    task: RobotTask,
) -> tuple["Robot | None", "tuple[int, str, str, int] | None"]:
    """task done 전이에 수반되는 도메인 부작용을 일괄 적용한다.

    - lower 완료     : parking record / slot 상태 전이.
    - move  완료     : robot.current_node_id 갱신, redis 경로 예약 해제.
    - 그 외(lift 등) : no-op.

    호출자는 (robot 객체 또는 None, slot_emit 튜플 또는 None) 을 받는다.
    robot 객체는 move 분기에서만 조회되며, 호출자가 standby 분기 등에서
    재조회를 피하기 위해 재사용할 수 있다.

    backfill 경로 (done ACK 누락 보정) 에서도 동일 헬퍼로 부작용을 적용하므로,
    "trigger task" 와 "backfilled task" 의 side-effect 일관성이 보장된다.
    """
    robot: Robot | None = None
    slot_emit: tuple[int, str, str, int] | None = None

    if task.task_type == "lower" and task.record_id is not None:
        slot_emit = _apply_parking_lower_transition(db, task)

    if task.task_type == "move":
        path = task.path  # JSON 컬럼 → list[dict]

        # ── current_node_id 갱신 ───────────────────────────────────────────────
        # standby 복귀 이동을 포함한 모든 move 완료 시 last apriltag 로 갱신한다.
        # standby 도 실제 위치이므로, 갱신하지 않으면 다음 _mark_task_done 의
        # pending=0 분기에서 _create_standby_task 가 "현재 노드 != STANDBY_NODE"
        # 로 판단해 standby 복귀 태스크를 무한히 재생성한다.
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
        # standby 포함 모든 move 완료 시 해제한다.
        # _create_standby_task()에서 reserve_path()를 호출하므로 반드시 release해야 한다.
        # path가 None이면 release_path() 내부의 for 루프에서 TypeError가 발생하므로 가드한다.
        if path:
            release_path(app.state.redis, robot_code, path)
            logger.info("[state] 경로 예약 해제 완료 | robot=%s task_id=%s", robot_code, task.id)

    return robot, slot_emit


def _apply_parking_lower_transition(db, task: RobotTask) -> tuple[int, str, str, int] | None:
    """lower 태스크 완료 시 record/slot 상태를 전이한다.

    입차 종결 (record.parking_status == "assigned"):
      - record.parking_status: assigned → parked
      - slot.status:           reserved → occupied

    출차 종결 (record.parking_status == "retrieve_requested"):
      - record.parking_status: retrieve_requested → retrieved
      - record.exit_time:      task.completed_at
      - slot.status:           occupied → available

    멱등성:
      이미 종결 상태(parked / retrieved) 인 record 에서 다시 lower done 이 들어와도
      no-op. _mark_task_done 의 중복 ACK 가드가 1차 방어선이지만, race / 수동 DB
      수정 등을 대비해 record.parking_status 도 다시 확인한다.

    Returns:
        commit 후 broadcast 할 (slot_id, slot_code, new_status, record_id) tuple.
        전이 불필요/스킵 시 None.
    """
    record = db.query(ParkingRecord).filter(ParkingRecord.id == task.record_id).first()
    if record is None:
        logger.warning("[state] lower 전이 — record 없음 | task_id=%d record_id=%d", task.id, task.record_id)
        return None

    if record.slot_id is None:
        # 슬롯 미배정 record 는 정상 입출차 흐름이 아니므로 전이 대상 아님.
        logger.warning("[state] lower 전이 — slot_id 없음 | record_id=%d", record.id)
        return None

    slot = db.query(ParkingSlot).filter(ParkingSlot.id == record.slot_id).first()
    if slot is None:
        logger.warning("[state] lower 전이 — slot 없음 | record_id=%d slot_id=%d", record.id, record.slot_id)
        return None

    if record.parking_status == "assigned":
        record.parking_status = "parked"
        slot.status = "occupied"
        logger.info(
            "[state] 입차 종결 전이 | record_id=%d plate=%s slot=%s assigned→parked / reserved→occupied",
            record.id, record.license_plate, slot.slot_code,
        )
        return (slot.id, slot.slot_code, "occupied", record.id)

    if record.parking_status == "retrieve_requested":
        record.parking_status = "retrieved"
        # task.completed_at 은 _mark_task_done 이 막 set 한 done 시각.
        # exit_time 을 같은 트랜잭션에서 동일 timestamp 로 채워 일관성을 맞춘다.
        record.exit_time = task.completed_at
        slot.status = "available"
        logger.info(
            "[state] 출차 종결 전이 | record_id=%d plate=%s slot=%s retrieve_requested→retrieved / occupied→available",
            record.id, record.license_plate, slot.slot_code,
        )
        return (slot.id, slot.slot_code, "available", record.id)

    # 그 외 상태(이미 parked/retrieved, 또는 unassigned 등) 는 전이 대상 아님 — no-op.
    logger.debug(
        "[state] lower 전이 스킵 (parking_status=%s) | record_id=%d",
        record.parking_status, record.id,
    )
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
