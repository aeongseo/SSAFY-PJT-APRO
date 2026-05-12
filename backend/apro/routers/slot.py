from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from schemas.enums import SlotStatus
from schemas.slot import (
    SlotDetailResponse,
    SlotItem,
    SlotListResponse,
    SlotRecordInfo,
)

router = APIRouter(prefix="/api/v1/slots", tags=["slots"])

ACTIVE_PARKING_STATUSES = ("assigned", "parked", "retrieve_requested")


@router.get("", response_model=SlotListResponse)
def list_slots(
    status: Optional[SlotStatus] = Query(
        None, description="슬롯 상태 필터 (available | occupied | reserved)"
    ),
    db: Session = Depends(get_db),
):
    """전체 슬롯 목록 및 상태

    total_slots / total_available은 필터와 무관한 전체 통계.
    items는 status 필터가 적용된 결과.
    """
    base_query = db.query(ParkingSlot)
    if status:
        base_query = base_query.filter(ParkingSlot.status == status)

    slots = base_query.order_by(ParkingSlot.id.asc()).all()

    total_slots = db.query(ParkingSlot).count()
    total_available = (
        db.query(ParkingSlot).filter(ParkingSlot.status == "available").count()
    )

    return SlotListResponse(
        total_slots=total_slots,
        total_available=total_available,
        items=[
            SlotItem(
                slot_id=s.id,
                slot_code=s.slot_code,
                apriltag_id=s.apriltag_id,
                status=s.status,
            )
            for s in slots
        ],
    )


@router.get("/{slot_id}", response_model=SlotDetailResponse)
def get_slot(slot_id: int, db: Session = Depends(get_db)):
    """슬롯 상세"""
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="slot not found")

    record_info = None
    if slot.status != "available":
        record = (
            db.query(ParkingRecord)
            .filter(
                ParkingRecord.slot_id == slot.id,
                ParkingRecord.parking_status.in_(ACTIVE_PARKING_STATUSES),
            )
            .order_by(ParkingRecord.entry_time.desc())
            .first()
        )
        if record:
            duration_minutes = 0
            if record.entry_time:
                now = datetime.now(timezone.utc)
                entry = record.entry_time
                if entry.tzinfo is None:
                    entry = entry.replace(tzinfo=timezone.utc)
                duration_minutes = int((now - entry).total_seconds() // 60)

            record_info = SlotRecordInfo(
                record_id=record.id,
                license_plate=record.license_plate,
                entry_time=record.entry_time,
                parking_status=record.parking_status,
                duration_minutes=duration_minutes,
            )

    return SlotDetailResponse(
        slot_id=slot.id,
        slot_code=slot.slot_code,
        apriltag_id=slot.apriltag_id,
        status=slot.status,
        record=record_info,
    )
