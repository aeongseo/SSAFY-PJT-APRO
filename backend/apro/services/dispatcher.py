"""
우선순위 큐 기반 태스크 배정 루프.

동작 흐름:
  1. 1초마다 큐 상태와 idle 로봇 목록을 확인한다.
  2. idle 로봇이 있고 큐가 비어 있지 않으면
     idle 로봇 수만큼 dequeue해 각 로봇에 태스크를 배정한다.
  3. 배정 실패 시 해당 태스크를 큐에 다시 넣어 재시도한다.
"""

import asyncio
import logging
import time

from fastapi import FastAPI

from database import SessionLocal
from graph.pathfinder import find_path_without_conflict
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.robot import Robot
from mqtt.publisher import publish_order
from services.path_service import ENTRY_NODE, EXIT_NODE, plan_entry_tasks, plan_exit_tasks, select_best_robot
from services.reservation import reserve_path
from services.robot_service import get_idle_robots
from services.task_queue import TaskQueue, QueuedTask
from vda5050.order_builder import new_order_id, next_header_id
from vda5050.schemas import build_order

logger = logging.getLogger(__name__)

_DEFAULT_SPEED: float = 60.0
_POLL_INTERVAL: float = 1.0  # idle 로봇 감지 주기 (초)


# ── 메인 루프 ─────────────────────────────────────────────────────────────────

async def dispatch_loop(app: FastAPI, queue: TaskQueue) -> None:
    """
    백그라운드에서 실행되는 무한 루프.
    앱 종료 시 CancelledError가 발생해 자동으로 종료된다.
    """
    logger.info("🚀 Dispatcher loop started")

    while True:
        try:
            await _tick(app, queue)
        except asyncio.CancelledError:
            logger.info("🛑 Dispatcher loop stopped")
            raise
        except Exception:
            logger.exception("Dispatcher 예기치 않은 오류 — 루프 계속")

        await asyncio.sleep(_POLL_INTERVAL)


async def _tick(app: FastAPI, queue: TaskQueue) -> None:
    """
    한 주기 처리.

    idle 로봇이 있으면 → 해당 로봇에 바로 배정
    idle 로봇이 없으면 → select_best_robot()으로 점수화해 가장 적합한 로봇에 배정
    """
    if queue.empty():
        return

    db = SessionLocal()
    try:
        idle_robots = get_idle_robots(db)

        task = await queue.dequeue_by_aging()
        if task is None:
            return

        G = app.state.graph
        r = app.state.redis

        # 태스크 유형별 목표 노드 (로봇 선택 점수 계산 기준)
        target_node = ENTRY_NODE if task.task_type == "entry" else EXIT_NODE

        try:
            if idle_robots:
                # idle 로봇 중 target_node까지 경로가 가장 짧은 로봇을 선택한다.
                robot = select_best_robot(
                    db=db, G=G, r=r, target_node=target_node,
                    candidates=idle_robots,
                )
            else:
                # idle 로봇이 없으면 전체 로봇을 대상으로 점수화해 선택한다.
                robot = select_best_robot(db=db, G=G, r=r, target_node=target_node)
        except RuntimeError as e:
            logger.warning("[dispatcher] 로봇 선택 실패 — 큐에 반환: %s", e)
            await _requeue(queue, task)
            return

        logger.info(
            "[dispatcher] dequeue | type=%s record_id=%d robot=%s idle=%s",
            task.task_type, task.record_id, robot.robot_code, bool(idle_robots),
        )

        success = await _assign(app, db, robot, task)
        if not success:
            await _requeue(queue, task)
    finally:
        db.close()


async def _requeue(queue: TaskQueue, task: QueuedTask) -> None:
    """배정 실패한 태스크를 큐에 다시 넣는다. enqueued_at을 유지해 aging이 누적된다."""
    if task.task_type == "entry":
        await queue.enqueue_entry(task.record_id)
    else:
        await queue.enqueue_exit(task.record_id)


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
    db.flush()
    task_snapshots = [(t.id, t.task_type, t.seq, t.path, t.destination) for t in tasks]
    db.commit()

    await _publish_tasks(app, robot, task_snapshots)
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
    db.flush()
    task_snapshots = [(t.id, t.task_type, t.seq, t.path, t.destination) for t in tasks]
    db.commit()

    await _publish_tasks(app, robot, task_snapshots)
    logger.info(
        "[dispatcher] 출차 배정 완료 | robot=%s record_id=%d",
        robot.robot_code, record_id,
    )
    return True


# ── MQTT 발행 ─────────────────────────────────────────────────────────────────

async def _publish_tasks(app: FastAPI, robot: Robot, task_snapshots: list) -> None:
    """태스크 목록을 VDA5050 Order로 변환해 MQTT로 발행한다."""
    mqtt_client = app.state.mqtt
    header_ids  = app.state.header_ids
    r           = app.state.redis

    prev_path = None
    for task_id, task_type, seq, task_path, destination in task_snapshots:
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

        order = build_order(
            serial_number=robot.robot_code,
            order_id=new_order_id(),
            header_id=new_hid,
            task_id=task_id,
            task_type=task_type,
            seq=seq,
            serialized_path=path_for_order,
            destination=destination,
        )

        if task_type == "move" and task_path:
            reserve_path(
                r=r,
                robot_id=robot.robot_code,
                path=task_path,
                t_start=time.time(),
                speed=_DEFAULT_SPEED,
            )
            logger.info(
                "[reserve] 경로 예약 | robot=%s task_id=%d nodes=%d",
                robot.robot_code, task_id, len(task_path),
            )

        logger.info(
            "[dispatcher→mqtt] 발행 | robot=%s task_id=%d type=%s seq=%d hid=%d",
            robot.robot_code, task_id, task_type, seq, new_hid,
        )
        await publish_order(mqtt_client, robot.robot_code, order.to_mqtt_payload())
