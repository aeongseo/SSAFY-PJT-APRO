from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.robot_task import RobotTask
from schemas.enums import ParkingStatus
from schemas.record import (
    RecordDetailResponse,
    RecordListItem,
    RecordListResponse,
    RecordTaskItem,
)
from services.auth import require_admin

# 주차 기록 조회 — 어드민 전용 (INFRA-292).
# 차량 번호판 / 입출차 시각 / 슬롯 배정 이력은 운영 정보라 키오스크 / 외부 노출 차단.
router = APIRouter(
    prefix="/api/v1/parking/records",
    tags=["parking-records"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=RecordListResponse)
def list_records(
    status: Optional[ParkingStatus] = Query(
        None,
        description="parking_status 필터 (unassigned | assigned | parked | retrieve_requested | retrieved)",
    ),
    date_from: Optional[datetime] = Query(None, description="시작 날짜 (ISO 8601)"),
    date_to: Optional[datetime] = Query(None, description="종료 날짜 (ISO 8601)"),
    license_plate: Optional[str] = Query(None, description="차량 번호 검색"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """전체 주차 기록 목록"""
    query = (
        db.query(ParkingRecord, ParkingSlot.slot_code)
        .outerjoin(ParkingSlot, ParkingRecord.slot_id == ParkingSlot.id)
    )

    if status:
        query = query.filter(ParkingRecord.parking_status == status)
    if date_from:
        query = query.filter(ParkingRecord.entry_time >= date_from)
    if date_to:
        query = query.filter(ParkingRecord.entry_time <= date_to)
    if license_plate:
        query = query.filter(ParkingRecord.license_plate.ilike(f"%{license_plate}%"))

    total = query.count()

    rows = (
        query.order_by(ParkingRecord.entry_time.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )

    items = [
        RecordListItem(
            record_id=record.id,
            license_plate=record.license_plate,
            slot_code=slot_code,
            parking_status=record.parking_status,
        )
        for record, slot_code in rows
    ]

    return RecordListResponse(total=total, items=items)


@router.get("/{record_id}", response_model=RecordDetailResponse)
def get_record(record_id: int, db: Session = Depends(get_db)):
    """주차 기록 상세"""
    record = (
        db.query(ParkingRecord).filter(ParkingRecord.id == record_id).first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="record not found")

    slot_code = None
    if record.slot_id:
        slot = (
            db.query(ParkingSlot).filter(ParkingSlot.id == record.slot_id).first()
        )
        slot_code = slot.slot_code if slot else None

    tasks = (
        db.query(RobotTask)
        .filter(RobotTask.record_id == record.id)
        .order_by(RobotTask.seq.asc())
        .all()
    )

    task_items = [
        RecordTaskItem(
            task_id=t.id,
            robot_id=t.robot_id,
            task_type=t.task_type,
            destination=t.destination,
            seq=t.seq,
            status=t.status,
            started_at=t.started_at,
            completed_at=t.completed_at,
        )
        for t in tasks
    ]

    return RecordDetailResponse(
        id=record.id,
        license_plate=record.license_plate,
        slot_id=record.slot_id,
        slot_code=slot_code,
        entry_time=record.entry_time,
        exit_time=record.exit_time,
        entry_status=record.entry_status,
        parking_status=record.parking_status,
        tasks=task_items,
    )
