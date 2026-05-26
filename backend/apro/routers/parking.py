import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

from database import get_db
from models.parking_record import ParkingRecord
from schemas.parking import (
    ParkingEntryRequest,
    ParkingExitRequest,
    ParkingQueuedResponse,
    ParkingResponse,
)
from services.events import emit_slot_status_changed_async
from services.path_service import ENTRY_NODE, EXIT_NODE, select_best_robot
from services.slot_assignment import assign_best_slot

router = APIRouter(prefix="/api/v1/parking", tags=["parking"])


@router.post("/entry", response_model=ParkingResponse)
async def entry_parking(
    request: Request,
    body: ParkingEntryRequest,
    db: Session = Depends(get_db),
):
    """
    입차 요청.

    요청 시점에 슬롯과 로봇을 선택하고, 해당 로봇의 우선순위 큐에 등록한다.
    실제 태스크 생성과 MQTT 발행은 dispatcher가 로봇이 idle 상태일 때 처리한다.
    """
    G = request.app.state.graph
    r = request.app.state.redis
    rqm = request.app.state.robot_queue_manager

    # 동시 입차 요청 시 같은 idle 로봇이 중복 선택되는 레이스 컨디션 방지.
    # select_best_robot → DB 커밋 → enqueue 전 구간을 락으로 묶어
    # "선택 시 본 상태가 enqueue 직전까지 변하지 않음"을 보장한다.
    # 동시에 select_best_robot 에 큐 크기 함수를 주입해, 이미 큐에 쌓여
    # 있지만 아직 RobotTask 로 풀리지 않은 작업도 점수에 반영한다.
    async with rqm.assignment_lock:
        try:
            robot = select_best_robot(
                db=db, G=G, r=r, target_node=ENTRY_NODE,
                queue_size_fn=rqm.queue_size,
            )
            slot, _ = assign_best_slot(db=db, G=G, r=r, robot_code=robot.robot_code)
        except RuntimeError as e:
            # 내부 원인은 서버 로그에만 (노드 ID / SQL 단편 외부 노출 차단).
            # 응답은 일반화된 사용자 메시지만.
            logger.warning("[entry] 배정 실패 license=%s reason=%s", body.license_plate, e)
            raise HTTPException(
                status_code=503,
                detail="현재 배정 가능한 슬롯/로봇이 없습니다. 잠시 후 다시 시도해 주세요.",
            )

        record = ParkingRecord(
            license_plate=body.license_plate,
            slot_id=slot.id,
            entry_status="confirmed",
            parking_status="assigned",
        )
        db.add(record)
        slot.status = "reserved"
        db.flush()

        record_id = record.id
        slot_code  = slot.slot_code
        db.commit()
        db.refresh(record)

        # 선택된 로봇의 큐에 등록한다. (락 내부에서 enqueue 까지 마쳐야 다음 요청의 select 가 갱신된 큐 크기를 본다)
        await rqm.enqueue_entry(robot.robot_code, record_id)
    logger.info(
        "[entry] 큐 등록 | robot=%s record_id=%d license=%s slot=%s",
        robot.robot_code, record_id, body.license_plate, slot_code,
    )

    # 슬롯이 reserved 로 전환된 사실을 대시보드에 브로드캐스트.
    await emit_slot_status_changed_async(
        request.app,
        slot_id=slot.id,
        slot_code=slot_code,
        status="reserved",
        record_id=record_id,
    )

    return {
        "id": record.id,
        "license_plate": record.license_plate,
        "entry_status": record.entry_status,
        "parking_status": record.parking_status,
        "slot_code": slot_code,
        "entry_time": record.entry_time,
        "slot_id": record.slot_id,
    }


@router.post("/exit", response_model=ParkingQueuedResponse)
async def exit_parking(
    request: Request,
    body: ParkingExitRequest,
    db: Session = Depends(get_db),
):
    """
    출차 요청.

    주차 중인 record를 조회해 retrieve_requested 상태로 전환하고,
    최적 로봇을 선택해 해당 로봇의 큐(출차 우선순위)에 등록한다.
    """
    G = request.app.state.graph
    r = request.app.state.redis
    rqm = request.app.state.robot_queue_manager

    record = (
        db.query(ParkingRecord)
        .filter(
            ParkingRecord.license_plate == body.license_plate,
            ParkingRecord.parking_status == "parked",
        )
        .order_by(ParkingRecord.id.desc())
        .first()
    )
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"주차 중인 차량을 찾을 수 없습니다: {body.license_plate}",
        )

    # 입차와 동일하게 select+enqueue 를 락으로 묶고, 큐 크기를 점수에 반영해 중복 배정을 막는다.
    async with rqm.assignment_lock:
        try:
            robot = select_best_robot(
                db=db, G=G, r=r, target_node=EXIT_NODE,
                queue_size_fn=rqm.queue_size,
            )
        except RuntimeError as e:
            # 내부 원인 노출 차단 — 서버 로그에만.
            logger.warning("[exit] 로봇 선택 실패 license=%s reason=%s", body.license_plate, e)
            raise HTTPException(
                status_code=503,
                detail="현재 배정 가능한 로봇이 없습니다. 잠시 후 다시 시도해 주세요.",
            )

        record.parking_status = "retrieve_requested"
        db.commit()

        # 출차는 입차보다 높은 우선순위로 로봇 큐에 등록된다.
        await rqm.enqueue_exit(robot.robot_code, record.id)
    logger.info(
        "[exit] 큐 등록 | robot=%s record_id=%d license=%s",
        robot.robot_code, record.id, body.license_plate,
    )

    return ParkingQueuedResponse(
        record_id=record.id,
        license_plate=record.license_plate,
        parking_status=record.parking_status,
        message="출차 요청이 접수됐습니다. 로봇 배정 후 진행됩니다.",
    )
