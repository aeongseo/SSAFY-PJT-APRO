from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List

from schemas.enums import ParkingStatus, SlotStatus


class SlotItem(BaseModel):
    slot_id: int
    slot_code: str
    apriltag_id: Optional[int] = None
    status: SlotStatus

    class Config:
        from_attributes = True


class SlotListResponse(BaseModel):
    total_slots: int
    total_available: int
    items: List[SlotItem]


class SlotRecordInfo(BaseModel):
    record_id: int
    license_plate: str
    entry_time: Optional[datetime] = None
    parking_status: ParkingStatus
    duration_minutes: int


class SlotDetailResponse(BaseModel):
    slot_id: int
    slot_code: str
    apriltag_id: Optional[int] = None
    status: SlotStatus
    record: Optional[SlotRecordInfo] = None
