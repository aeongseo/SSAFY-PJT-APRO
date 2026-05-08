import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

from database import get_db
from models.parking_record import ParkingRecord
from schemas.parking import ParkingEntryRequest, ParkingResponse
from services.path_service import ENTRY_NODE, plan_entry_tasks, select_best_robot
from services.reservation import reserve_path
from services.slot_assignment import assign_best_slot
from vda5050.order_builder import new_order_id, next_header_id
from vda5050.schemas import build_order
from mqtt.publisher import publish_order

# 로봇 이동 속도 기본값 (단위/초). reserve_path()의 노드 체류 시간 계산에 사용한다.
_DEFAULT_SPEED: float = 60.0

router = APIRouter(prefix="/parking", tags=["parking"])


@router.post("/entry", response_model=ParkingResponse)
async def entry_parking(
    request: Request,
    body: ParkingEntryRequest,
    db: Session = Depends(get_db),
):
    """입차 요청"""
    G = request.app.state.graph
    r = request.app.state.redis
    # MQTT 클라이언트와 headerId 테이블은 lifespan에서 초기화된 공유 상태다.
    mqtt_client = request.app.state.mqtt
    header_ids  = request.app.state.header_ids

    try:
        robot = select_best_robot(db=db, G=G, r=r, target_node=ENTRY_NODE)
        slot, path = assign_best_slot(db=db, G=G, r=r, robot_code=robot.robot_code)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    record = ParkingRecord(
        license_plate=body.license_plate,
        slot_id=slot.id,
        entry_status="confirmed",
        parking_status="assigned",
    )
    db.add(record)
    db.flush()

    tasks = plan_entry_tasks(db=db, G=G, r=r, robot=robot,
                             entry_to_slot_path=path, record_id=record.id)

    slot.status = "reserved"
    # commit 전 flush로 task.id(PK)를 확보한다.
    # commit 이후 SQLAlchemy가 객체를 만료(expire)시키므로
    # publish에 필요한 필드를 미리 튜플로 복사해 둔다.
    db.flush()
    task_snapshots = [
        (t.id, t.task_type, t.seq, t.path, t.destination)
        for t in tasks
    ]

    db.commit()
    db.refresh(record)

    # 태스크 배정 직후, 각 태스크를 VDA5050 Order로 변환해 로봇에 발행한다.
    prev_path = None
    for task_id, task_type, seq, task_path, destination in task_snapshots:
        if task_path:
            # move 태스크: DB에 저장된 직렬화 경로를 그대로 사용한다.
            path_for_order = task_path
            prev_path = task_path
        elif prev_path:
            # lift/lower 태스크: 자체 경로가 없다.
            # 로봇은 직전 move 태스크 완료 후 끝 노드에 정지해 있으므로
            # 그 노드 1개를 단일 노드 경로로 사용한다.
            # (VDA5050 Order는 노드가 최소 1개 필요하다)
            path_for_order = [prev_path[-1]]
        else:
            # 직전 경로 정보가 없는 예외 상황 — 발행을 건너뛴다.
            continue

        # headerId는 로봇별로 단조 증가해야 한다.
        # 첫 발행 시 header_ids에 키가 없으므로 -1을 기본값으로 사용하면
        # next_header_id(-1) = 0 이 되어 0에서 시작하는 VDA5050 규칙을 따른다.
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

        # move 태스크에 한해 publish 직전 경로를 Redis에 선점 예약한다.
        # publish 이후 예약하면 다른 로봇의 경로 계획 요청 시 충돌 판정이 누락될 수 있다.
        if task_type == "move" and task_path:
            reserve_path(
                r=r,
                robot_id=robot.robot_code,
                path=task_path,
                t_start=time.time(),
                speed=_DEFAULT_SPEED,
            )
            logger.info(
                "[reserve] 경로 예약 완료 | robot=%s task_id=%d nodes=%d",
                robot.robot_code, task_id, len(task_path),
            )

        logger.info(
            "[task→order] 발행 시도 | robot=%s task_id=%d type=%s seq=%d header_id=%d",
            robot.robot_code, task_id, task_type, seq, new_hid,
        )
        await publish_order(mqtt_client, robot.robot_code, order.to_mqtt_payload())

    return {
        "id": record.id,
        "license_plate": record.license_plate,
        "entry_status": record.entry_status,
        "parking_status": record.parking_status,
        "slot_code": slot.slot_code,
        "entry_time": record.entry_time,
        "slot_id": record.slot_id,
    }
