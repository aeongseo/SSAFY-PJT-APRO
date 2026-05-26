from datetime import datetime
from typing import List

from pydantic import BaseModel


class LocationLatestResponse(BaseModel):
    pos_x: float
    pos_y: float
    heading: float
    time: datetime


class LocationHistoryItem(BaseModel):
    time: datetime
    pos_x: float
    pos_y: float
    heading: float


class LocationHistoryResponse(BaseModel):
    robot_id: int
    items: List[LocationHistoryItem]
