from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from schemas.slot import (
    SlotDetailResponse,
    SlotItem,
    SlotListResponse,
    SlotRecordInfo,
)

router = APIRouter(prefix="/slots", tags=["slots"])

ACTIVE_PARKING_STATUSES = ("assigned", "parked", "retrieve_requested")


@router.get("", response_model=SlotListResponse)
def list_slots(
    status: Optional[str] = Query(
        None, description="available | occupied | reserved"
    ),
    db: Session = Depends(get_db),
):
    """전체 슬롯 목록 및 상태"""
    base_query = db.query(ParkingSlot)
    if status:
        base_query = base_query.filter(ParkingSlot.status == status)

    slots = base_query.order_by(ParkingSlot.id.asc()).all()

    total = db.query(ParkingSlot).count()
    available = (
        db.query(ParkingSlot).filter(ParkingSlot.status == "available").count()
    )

    return SlotListResponse(
        total=total,
        available=available,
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
