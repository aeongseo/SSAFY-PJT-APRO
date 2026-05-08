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
from services.slot_assignment import assign_best_slot

router = APIRouter(prefix="/parking", tags=["parking"])


@router.post("/entry", response_model=ParkingResponse)
async def entry_parking(
    request: Request,
    body: ParkingEntryRequest,
    db: Session = Depends(get_db),
):
    """
    입차 요청.

    슬롯을 즉시 선점하고 ParkingRecord를 생성한 뒤 우선순위 큐에 등록한다.
    로봇 배정과 MQTT 발행은 dispatcher가 idle 로봇을 감지한 시점에 수행한다.
    """
    G = request.app.state.graph
    r = request.app.state.redis
    queue = request.app.state.task_queue

    # 슬롯을 즉시 선점해 동시 입차 요청 간 중복 배정을 방지한다.
    # 실제 로봇 배정 전이므로 경로 충돌 제외용 robot_code는 "__pending__"을 사용한다.
    try:
        slot, _ = assign_best_slot(db=db, G=G, r=r, robot_code="__pending__")
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    record = ParkingRecord(
        license_plate=body.license_plate,
        slot_id=slot.id,
        entry_status="confirmed",
        parking_status="assigned",
    )
    db.add(record)
    slot.status = "reserved"
    db.flush()  # record.id 확보

    record_id = record.id
    slot_code  = slot.slot_code
    db.commit()
    db.refresh(record)

    await queue.enqueue_entry(record_id)
    logger.info(
        "[entry] 큐 등록 | record_id=%d license=%s slot=%s",
        record_id, body.license_plate, slot_code,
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

    주차 중인 record를 조회해 retrieve_requested 상태로 전환하고
    우선순위 큐(출차 우선)에 등록한다.
    로봇 배정과 MQTT 발행은 dispatcher가 처리한다.
    """
    queue = request.app.state.task_queue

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

    record.parking_status = "retrieve_requested"
    db.commit()

    await queue.enqueue_exit(record.id)
    logger.info(
        "[exit] 큐 등록 | record_id=%d license=%s",
        record.id, body.license_plate,
    )

    return ParkingQueuedResponse(
        record_id=record.id,
        license_plate=record.license_plate,
        parking_status=record.parking_status,
        message="출차 요청이 접수됐습니다. 로봇 배정 후 진행됩니다.",
    )
