from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from schemas.enums import EntryStatus, ParkingStatus


class ParkingEntryRequest(BaseModel):
    license_plate: str


class ParkingExitRequest(BaseModel):
    license_plate: str


class ParkingQueuedResponse(BaseModel):
    """큐 등록 확인 응답."""
    record_id: int
    license_plate: str
    parking_status: ParkingStatus
    message: str


class ParkingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    license_plate: str
    entry_status: EntryStatus
    parking_status: ParkingStatus
    slot_code: Optional[str] = None
    entry_time: Optional[datetime] = None
    slot_id: Optional[int] = None