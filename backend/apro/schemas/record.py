from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List

from schemas.enums import EntryStatus, ParkingStatus, TaskStatus, TaskType


class RecordListItem(BaseModel):
    record_id: int
    license_plate: str
    slot_code: Optional[str] = None
    parking_status: ParkingStatus


class RecordListResponse(BaseModel):
    total: int
    items: List[RecordListItem]


class RecordTaskItem(BaseModel):
    task_id: int
    task_type: TaskType
    status: TaskStatus
    seq: int


class RecordDetailResponse(BaseModel):
    id: int
    license_plate: str
    slot_id: Optional[int] = None
    slot_code: Optional[str] = None
    entry_time: Optional[datetime] = None
    exit_time: Optional[datetime] = None
    entry_status: Optional[EntryStatus] = None
    parking_status: ParkingStatus
    tasks: List[RecordTaskItem] = []
