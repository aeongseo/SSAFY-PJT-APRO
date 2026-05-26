from sqlalchemy import Column, Integer, String, Enum
from models.base import Base

class ParkingSlot(Base):
    __tablename__ = "parking_slot"

    id = Column(Integer, primary_key=True, autoincrement=True)
    slot_code = Column(String(20), unique=True, nullable=False)
    apriltag_id = Column(Integer, nullable=True)
    
    status = Column(
        Enum("available", "occupied", "reserved", name="slot_status"),
        default="available",
        nullable=False
    )