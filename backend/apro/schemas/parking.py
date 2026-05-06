from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class ParkingEntryRequest(BaseModel):
    license_plate: str

class ParkingResponse(BaseModel):
    record_id: int
    license_plate: str
    entry_status: str
    parking_status: str
    slot_code: Optional[str] = None
    entry_time: Optional[datetime] = None
    slot_id: Optional[int] = None   # 내부용

    class Config:
        from_attributes = True