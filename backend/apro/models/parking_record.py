# backend/apro/models/parking_record.py
from sqlalchemy import Column, Integer, String, Enum, DateTime, ForeignKey
from sqlalchemy.sql import func
from models.base import Base

class ParkingRecord(Base):
    __tablename__ = "parking_record"

    id = Column(Integer, primary_key=True, autoincrement=True)
    license_plate = Column(String(20), nullable=False)

    slot_id = Column(Integer, ForeignKey("parking_slot.id"), nullable=True)

    entry_time = Column(DateTime(timezone=True), server_default=func.now())
    exit_time = Column(DateTime(timezone=True), nullable=True)

    entry_status = Column(
        Enum("confirmed", "rejected", name="entry_status"),
        default="confirmed"
    )

    parking_status = Column(
        Enum(
            "unassigned", "assigned", "parked",
            "retrieve_requested", "retrieved",
            name="parking_status"
        ),
        default="unassigned",
        nullable=False
    )