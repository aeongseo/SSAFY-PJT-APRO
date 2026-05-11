from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class RecordListItem(BaseModel):
    record_id: int
    license_plate: str
    slot_code: Optional[str] = None
    parking_status: str


class RecordListResponse(BaseModel):
    total: int
    items: List[RecordListItem]


class RecordTaskItem(BaseModel):
    task_id: int
    task_type: str
    status: str
    seq: int


class RecordDetailResponse(BaseModel):
    id: int
    license_plate: str
    slot_id: Optional[int] = None
    slot_code: Optional[str] = None
    entry_time: Optional[datetime] = None
    exit_time: Optional[datetime] = None
    entry_status: Optional[str] = None
    parking_status: str
    tasks: List[RecordTaskItem] = []
