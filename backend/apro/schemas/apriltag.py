from typing import List, Optional

from pydantic import BaseModel

from schemas.enums import AprilTagZone


class AprilTagItem(BaseModel):
    id: int
    pos_x: float
    pos_y: float
    zone: Optional[AprilTagZone] = None


class AprilTagListResponse(BaseModel):
    items: List[AprilTagItem]
