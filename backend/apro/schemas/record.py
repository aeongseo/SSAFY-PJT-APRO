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
    """주차 기록 상세에 포함되는 연관 태스크 한 건."""

    task_id: int
    robot_id: int                          # 어떤 로봇이 수행했는지 식별
    task_type: TaskType                    # move | lift | lower
    destination: Optional[str] = None      # entry | slot | exit | standby (move 일 때만)
    seq: int
    status: TaskStatus                     # pending | in_progress | done | cancelled
    started_at: Optional[datetime] = None  # 미시작 시 null
    completed_at: Optional[datetime] = None  # 미완료 시 null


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
