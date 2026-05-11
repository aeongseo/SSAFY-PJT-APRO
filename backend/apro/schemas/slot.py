from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class SlotItem(BaseModel):
    slot_id: int
    slot_code: str
    apriltag_id: Optional[int] = None
    status: str

    class Config:
        from_attributes = True


class SlotListResponse(BaseModel):
    total: int
    available: int
    items: List[SlotItem]


class SlotRecordInfo(BaseModel):
    record_id: int
    license_plate: str
    entry_time: Optional[datetime] = None
    parking_status: str
    duration_minutes: int


class SlotDetailResponse(BaseModel):
    slot_id: int
    slot_code: str
    apriltag_id: Optional[int] = None
    status: str
    record: Optional[SlotRecordInfo] = None
