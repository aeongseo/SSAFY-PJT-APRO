from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from schemas.parking import ParkingEntryRequest, ParkingResponse
from database import get_db, init_db

router = APIRouter(prefix="/parking", tags=["parking"])

@router.post("/entry", response_model=ParkingResponse)
def entry_parking(
    request: ParkingEntryRequest,
    db: Session = Depends(get_db)
):
    """입차 요청"""
    # 빈 슬롯 찾기 (임시 로직)
    slot = db.query(ParkingSlot).filter(ParkingSlot.status == "available").first()

    if not slot:
        raise HTTPException(status_code=400, detail="빈 슬롯이 없습니다.")

    # parking_record 생성
    record = ParkingRecord(
        license_plate=request.license_plate,
        slot_id=slot.id,
        entry_status="confirmed",
        parking_status="assigned"
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # 슬롯 상태 변경
    slot.status = "reserved"
    db.commit()

    return record


@router.post("/exit", response_model=ParkingResponse)
def exit_parking(
    request: ParkingEntryRequest,
    db: Session = Depends(get_db)
):
    """출차 요청"""
    record = db.query(ParkingRecord).filter(
        ParkingRecord.license_plate == request.license_plate,
        ParkingRecord.parking_status.in_(["parked", "assigned"])
    ).first()

    if not record:
        raise HTTPException(status_code=404, detail="해당 차량의 주차 기록을 찾을 수 없습니다.")

    record.parking_status = "retrieve_requested"
    db.commit()
    db.refresh(record)

    return record