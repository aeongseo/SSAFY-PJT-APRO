"""
MQTT 재연결 시 미완 order 자동 재발행 + 조건부 stopPause 발행.

connection_handler 가 OFFLINE→ONLINE 전이를 감지한 직후 호출된다.
로봇은 MQTT 끊김 시 자체 pause 상태로 진입하므로, 자동 resume 신호와
미수신 order 재발행을 함께 수행해야 작업이 끊김 없이 이어진다.

운영자가 수동 estop 으로 정지시킨 로봇은 자동 resume 대상에서 제외한다.
활성 manual_stop emergency_log 가 존재하면 stopPause 발행을 건너뛰고,
운영자가 명시적으로 POST /robots/{id}/resume 으로 풀어야 한다.

재발행 안전성: 로봇 측이 (orderId, orderUpdateId) 기반 dedup 을 책임지므로
같은 order 를 여러 번 publish 해도 중복 노드 실행은 발생하지 않는다.
"""

import logging
from typing import TYPE_CHECKING

import aiomqtt

from database import SessionLocal
from models.emergency_log import EmergencyLog
from models.robot import Robot
from models.robot_task import RobotTask
from mqtt.publisher import publish_instant_action
from services.dispatcher import publish_tasks
from services.events import _schedule_in_loop
from vda5050.instant_action import build_resume_payload
from vda5050.order_builder import next_header_id

if TYPE_CHECKING:
    from fastapi import FastAPI

logger = logging.getLogger(__name__)


def schedule_recovery_threadsafe(app: "FastAPI", robot_id: int) -> None:
    """
    스레드 컨텍스트(예: connection_handler 의 executor 스레드)에서 호출되어
    메인 이벤트 루프에 recovery 코루틴을 안전하게 스케줄한다.
    """
    _schedule_in_loop(app, recover_robot_on_reconnect(app, robot_id))


async def recover_robot_on_reconnect(app: "FastAPI", robot_id: int) -> None:
    """
    로봇이 ONLINE 으로 복구된 직후 호출. 두 가지 작업을 수행한다:
      1) 활성 manual_stop emergency_log 가 없으면 stopPause 발행 (자체 pause 해제).
      2) 해당 로봇의 미완(pending/in_progress) 태스크 중 order_id 가 있는 것을
         같은 (orderId, orderUpdateId) 로 재발행. 로봇 측 dedup 이 중복을 처리한다.

    실패는 로그만 남기고 호출자에게 예외를 전파하지 않는다 (best-effort 복구).
    """
    # ── 1) 로봇·emergency·미완 태스크 조회 ─────────────────────────────────────
    db = SessionLocal()
    try:
        robot = db.query(Robot).filter(Robot.id == robot_id).first()
        if robot is None:
            logger.warning("[reconnect_recovery] 로봇 없음 | robot_id=%d", robot_id)
            return

        robot_code = robot.robot_code

        manual_stop_active = (
            db.query(EmergencyLog)
            .filter(
                EmergencyLog.robot_id == robot_id,
                EmergencyLog.reason == "manual_stop",
                EmergencyLog.resolved_at.is_(None),
            )
            .first()
            is not None
        )

        pending_tasks = (
            db.query(RobotTask)
            .filter(
                RobotTask.robot_id == robot_id,
                RobotTask.status.in_(["pending", "in_progress"]),
                RobotTask.order_id.isnot(None),
            )
            .order_by(RobotTask.seq.asc())
            .all()
        )
        # publish_tasks 가 요구하는 스냅샷 튜플 형태로 변환 (DB 세션 닫기 전에).
        snapshots = [
            (t.id, t.task_type, t.seq, t.path, t.destination, t.order_id, t.order_update_id)
            for t in pending_tasks
        ]
    finally:
        db.close()

    # ── 2) stopPause 발행 (조건부) ────────────────────────────────────────────
    if manual_stop_active:
        logger.info(
            "[reconnect_recovery] 활성 manual_stop 존재 — stopPause 자동 발행 생략 | robot=%s",
            robot_code,
        )
    else:
        await _publish_stop_pause(app, robot_code)

    # ── 3) 미완 order 재발행 ─────────────────────────────────────────────────
    if not snapshots:
        logger.info("[reconnect_recovery] 재발행 대상 없음 | robot=%s", robot_code)
        return

    # publish_tasks 는 robot 객체를 받는데, DB detach 상태여도 robot_code 만 참조하므로
    # 새 세션에서 다시 fetch 해 attach 된 상태로 넘긴다 (dispatcher 와 동일 패턴).
    db = SessionLocal()
    try:
        robot = db.query(Robot).filter(Robot.id == robot_id).first()
        if robot is None:
            logger.warning("[reconnect_recovery] 재발행 직전 로봇 사라짐 | robot_id=%d", robot_id)
            return
        try:
            await publish_tasks(app, robot, snapshots)
            logger.info(
                "[reconnect_recovery] 미완 order 재발행 완료 | robot=%s count=%d",
                robot_code, len(snapshots),
            )
        except aiomqtt.MqttError as e:
            logger.error(
                "[reconnect_recovery] 재발행 실패 (MQTT) | robot=%s error=%s",
                robot_code, e,
            )
        except Exception:
            logger.exception(
                "[reconnect_recovery] 재발행 실패 (예기치 않은 오류) | robot=%s",
                robot_code,
            )
    finally:
        db.close()


async def _publish_stop_pause(app: "FastAPI", robot_code: str) -> None:
    """VDA5050 stopPause instantAction 을 발행한다. 실패해도 예외를 전파하지 않는다."""
    mqtt_client = app.state.mqtt
    if mqtt_client is None:
        logger.warning(
            "[reconnect_recovery] MQTT 미연결 — stopPause 발행 생략 | robot=%s",
            robot_code,
        )
        return

    header_ids: dict = app.state.header_ids
    new_hid = next_header_id(header_ids.get(robot_code, -1))
    header_ids[robot_code] = new_hid

    payload = build_resume_payload(serial_number=robot_code, header_id=new_hid)
    try:
        await publish_instant_action(mqtt_client, robot_code, payload)
        logger.info("[reconnect_recovery] stopPause 발행 | robot=%s hid=%d", robot_code, new_hid)
    except aiomqtt.MqttError as e:
        logger.error(
            "[reconnect_recovery] stopPause 발행 실패 | robot=%s error=%s",
            robot_code, e,
        )
