from sqlalchemy import Column, Integer, String, Enum, DateTime, ForeignKey
from sqlalchemy.sql import func
from models.base import Base

class EmergencyLog(Base):
    __tablename__ = "emergency_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    robot_id = Column(Integer, ForeignKey("robot.id"), nullable=False)
    task_id = Column(Integer, ForeignKey("robot_task.id"), nullable=True)

    reason = Column(
        Enum(
            "sensor_error", "pair_disconnected", "alignment_failed",
            "apriltag_timeout", "path_deviation", "manual_stop",
            name="emergency_reason"
        ),
        nullable=False
    )
    occurred_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)