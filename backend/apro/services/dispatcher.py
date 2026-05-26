"""
로봇별 우선순위 큐 기반 태스크 배정 루프.

동작 흐름:
  1. 1초마다 모든 로봇의 큐를 순회한다.
  2. 로봇이 idle 상태이고 해당 로봇의 큐가 비어 있지 않으면
     aging이 적용된 우선순위로 태스크를 꺼내 배정한다.
  3. 배정 실패 시 해당 태스크를 동일 로봇의 큐에 다시 넣어 재시도한다.
"""

import asyncio
import logging
import time

import aiomqtt

from fastapi import FastAPI

from database import SessionLocal
from graph.pathfinder import find_path_without_conflict
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.robot import Robot
from mqtt.publisher import publish_order
from services.path_service import (
    ENTRY_NODE,
    determine_start_motion_mode,
    plan_entry_tasks,
    plan_exit_tasks,
)
from services.reservation import reserve_path
from services.robot_service import is_unavailable
from services.task_queue import RobotQueueManager, QueuedTask
from vda5050.order_builder import find_first_turn_index, new_order_id, next_header_id
from vda5050.schemas import build_order

logger = logging.getLogger(__name__)

_DEFAULT_SPEED: float = 60.0
_POLL_INTERVAL: float = 1.0  # 순회 주기 (초)

# 동일 record 재시도 한도 (INFRA-294).
# 일시적 MQTT 단절 / 경로 충돌 등은 회복 가능하지만 무한 루프는 막아야 한다.
# 한도 초과 시 큐에서 제거 + ERROR 로그 (운영자 grep / 모니터링으로 감지).
MAX_DISPATCH_ATTEMPTS: int = 5


# ── 메인 루프 ─────────────────────────────────────────────────────────────────

async def dispatch_loop(app: FastAPI, rqm: RobotQueueManager) -> None:
    """
    백그라운드에서 실행되는 무한 루프.
    앱 종료 시 CancelledError가 발생해 자동으로 종료된다.
    """
    logger.info("🚀 Dispatcher loop started")

    while True:
        try:
            await _tick(app, rqm)
        except asyncio.CancelledError:
            logger.info("🛑 Dispatcher loop stopped")
            raise
        except Exception:
            logger.exception("Dispatcher 예기치 않은 오류 — 루프 계속")

        await asyncio.sleep(_POLL_INTERVAL)


async def _tick(app: FastAPI, rqm: RobotQueueManager) -> None:
    """
    한 주기 처리.
    모든 로봇의 큐를 순회해 태스크를 MQTT로 즉시 발행한다.
    estop 상태인 로봇만 건너뛴다. 로봇은 수신한 태스크를 내부적으로 순서대로 실행한다.
    """
    queues = rqm.all_queues()
    if not queues:
        return

    db = SessionLocal()
    try:
        for robot_code, queue in queues.items():
            if queue.empty():
                continue

            robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
            if robot is None or is_unavailable(robot):
                continue

            task = await queue.dequeue_by_aging()
            if task is None:
                continue

            logger.info(
                "[dispatcher] dequeue | robot=%s type=%s record_id=%d status=%s",
                robot_code, task.task_type, task.record_id, robot.status,
            )

            success = await _assign(app, db, robot, task)
            if not success:
                await _requeue(rqm, robot_code, task)
    finally:
        db.close()


# ── 태스크 배정 ───────────────────────────────────────────────────────────────

async def _assign(app: FastAPI, db, robot: Robot, task: QueuedTask) -> bool:
    """태스크 종류에 따라 입차 또는 출차 배정을 수행한다."""
    try:
        if task.task_type == "entry":
            return await _assign_entry(app, db, robot, task.record_id)
        elif task.task_type == "exit":
            return await _assign_exit(app, db, robot, task.record_id)
        else:
            logger.error("알 수 없는 task_type: %s", task.task_type)
            return False
    except Exception:
        logger.exception(
            "배정 처리 중 오류 | type=%s record_id=%d robot=%s",
            task.task_type, task.record_id, robot.robot_code,
        )
        return False


async def _assign_entry(app: FastAPI, db, robot: Robot, record_id: int) -> bool:
    """
    입차 배정.
    슬롯은 API 단계에서 이미 선점됐으므로, entry→slot 경로만 재계산해
    태스크를 생성하고 MQTT로 발행한다.
    """
    G = app.state.graph
    r = app.state.redis

    record = db.query(ParkingRecord).filter(ParkingRecord.id == record_id).first()
    if record is None:
        logger.error("입차 record 없음 | record_id=%d", record_id)
        return False

    slot = db.query(ParkingSlot).filter(ParkingSlot.id == record.slot_id).first()
    if slot is None or slot.apriltag_id is None:
        logger.error("슬롯 정보 없음 | record_id=%d", record_id)
        return False

    # 배정 시점의 최신 Redis 예약 상태를 반영해 경로를 재계산한다.
    try:
        entry_to_slot_path, _ = find_path_without_conflict(
            G, r, robot.robot_code, ENTRY_NODE, slot.apriltag_id,
            t_start=time.time(), speed=_DEFAULT_SPEED,
        )
    except Exception as e:
        logger.error(
            "entry→slot 경로 계산 실패 | robot=%s slot=%s error=%s",
            robot.robot_code, slot.slot_code, e,
        )
        return False

    tasks = plan_entry_tasks(
        db=db, G=G, r=r, robot=robot,
        entry_to_slot_path=entry_to_slot_path,
        record_id=record_id,
    )
    # 경로 재계산 시 동일 order_id + 증가된 orderUpdateId로 재발행할 수 있도록
    # 최초 dispatch 시점에 order_id를 생성해 DB에 저장한다.
    for task in tasks:
        task.order_id = new_order_id()
        task.order_update_id = 0
    db.flush()
    task_snapshots = [(t.id, t.task_type, t.seq, t.path, t.destination, t.order_id, t.order_update_id) for t in tasks]
    db.commit()

    await publish_tasks(app, robot, task_snapshots)
    logger.info(
        "[dispatcher] 입차 배정 완료 | robot=%s record_id=%d slot=%s",
        robot.robot_code, record_id, slot.slot_code,
    )
    return True


async def _assign_exit(app: FastAPI, db, robot: Robot, record_id: int) -> bool:
    """
    출차 배정.
    plan_exit_tasks가 record의 slot_id로 슬롯 위치를 조회해 경로를 계산한다.
    """
    G = app.state.graph
    r = app.state.redis

    tasks = plan_exit_tasks(
        db=db, G=G, r=r, robot=robot,
        record_id=record_id,
        t_start=time.time(), speed=_DEFAULT_SPEED,
    )
    # 경로 재계산 시 동일 order_id + 증가된 orderUpdateId로 재발행할 수 있도록
    # 최초 dispatch 시점에 order_id를 생성해 DB에 저장한다.
    for task in tasks:
        task.order_id = new_order_id()
        task.order_update_id = 0
    db.flush()
    task_snapshots = [(t.id, t.task_type, t.seq, t.path, t.destination, t.order_id, t.order_update_id) for t in tasks]
    db.commit()

    await publish_tasks(app, robot, task_snapshots)
    logger.info(
        "[dispatcher] 출차 배정 완료 | robot=%s record_id=%d",
        robot.robot_code, record_id,
    )
    return True


async def _requeue(rqm: RobotQueueManager, robot_code: str, task: QueuedTask) -> None:
    """배정 실패한 태스크를 동일 로봇의 큐에 다시 넣는다.

    재시도 한도 (INFRA-294):
      attempts 가 MAX_DISPATCH_ATTEMPTS 도달하면 큐에 다시 넣지 않고 ERROR 로그만 남긴다.
      운영자가 grep / 모니터링으로 감지해 수동 개입 (예: 로봇 estop 해제, 슬롯 수동 정리,
      record 직접 cancel) 한다. 무한 루프 방지가 1차 목표.
    """
    new_attempts = task.attempts + 1
    if new_attempts >= MAX_DISPATCH_ATTEMPTS:
        logger.error(
            "[dispatcher] 재시도 한도(%d) 초과 — 큐에서 제거 | robot=%s type=%s record_id=%d",
            MAX_DISPATCH_ATTEMPTS, robot_code, task.task_type, task.record_id,
        )
        return

    # 재시도 횟수만 올려서 같은 큐에 다시 삽입. enqueued_at 은 원본 유지 (aging 보존).
    requeued = QueuedTask(
        base_priority=task.base_priority,
        enqueued_at=task.enqueued_at,
        task_type=task.task_type,
        record_id=task.record_id,
        attempts=new_attempts,
    )
    queue = rqm.get_queue(robot_code)
    if queue is None:
        # 로봇 큐가 없는 희박 케이스 — 처음 인큐와 동일하게 새로 만든다.
        if task.task_type == "entry":
            await rqm.enqueue_entry(robot_code, task.record_id)
        else:
            await rqm.enqueue_exit(robot_code, task.record_id)
        return
    await queue.enqueue_existing(requeued)


# ── MQTT 발행 ─────────────────────────────────────────────────────────────────

async def publish_tasks(app: FastAPI, robot: Robot, task_snapshots: list) -> None:
    """태스크 목록을 VDA5050 Order로 변환해 MQTT로 발행한다.

    재발행 시(예: MQTT 재연결 복구) 동일 (order_id, order_update_id) 로 호출하면
    로봇 측 dedup 이 중복 노드 실행을 방지한다. reconnect_recovery 모듈에서도 재사용한다.
    """
    mqtt_client = app.state.mqtt
    if mqtt_client is None:
        raise aiomqtt.MqttError("MQTT 연결 없음 — 재연결 대기 중")
    header_ids  = app.state.header_ids
    r           = app.state.redis

    # 사이클 시작 시점에 직전 done 이력으로 초기 모드를 결정한다.
    # 사이클 내 여러 move 태스크가 발행되는 경우(예: 입차의 move→entry / move→slot),
    # 같은 사이클의 앞선 move는 아직 done 이 아니므로 DB 조회만으로는 토글이 반영되지 않는다.
    # 따라서 사이클 내에서는 메모리상 토글/리셋으로 추적한다.
    db = SessionLocal()
    try:
        current_motion_mode = determine_start_motion_mode(db, robot.id)
    finally:
        db.close()

    prev_path = None
    for task_id, task_type, seq, task_path, destination, order_id, order_update_id in task_snapshots:
        if task_path:
            path_for_order = task_path
            prev_path = task_path
        elif prev_path:
            # lift/lower는 직전 move의 마지막 노드를 단일 노드 경로로 사용한다.
            path_for_order = [prev_path[-1]]
        else:
            continue

        new_hid = next_header_id(header_ids.get(robot.robot_code, -1))
        header_ids[robot.robot_code] = new_hid

        # DB에 저장된 order_id를 그대로 사용한다.
        # 경로 재계산 시 동일 order_id에 orderUpdateId만 올려 재발행하므로
        # 즉석 생성(new_order_id()) 대신 저장된 값을 참조한다.
        order = build_order(
            serial_number=robot.robot_code,
            order_id=order_id,
            order_update_id=order_update_id,
            header_id=new_hid,
            task_id=task_id,
            task_type=task_type,
            seq=seq,
            serialized_path=path_for_order,
            destination=destination,
            start_motion_mode=current_motion_mode,
        )

        # 같은 사이클 내 다음 move 를 위해 모드 갱신.
        # 회전 포함 move → reverse 로 리셋, 직선 move → 반대로 토글.
        # lift/lower 는 모션 모드에 영향 없음.
        if task_type == "move" and task_path:
            if find_first_turn_index(task_path) != -1:
                current_motion_mode = "reverse"
            else:
                current_motion_mode = "forward" if current_motion_mode == "reverse" else "reverse"

        if task_type == "move" and task_path:
            reserve_path(
                r=r,
                robot_id=robot.robot_code,
                path=task_path,
                t_start=time.time(),
                speed=_DEFAULT_SPEED,
            )

        logger.info(
            "[dispatcher→mqtt] 발행 | robot=%s task_id=%d type=%s seq=%d hid=%d",
            robot.robot_code, task_id, task_type, seq, new_hid,
        )
        await publish_order(mqtt_client, robot.robot_code, order.to_mqtt_payload())
