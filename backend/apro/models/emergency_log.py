from sqlalchemy import Column, Integer, String, Enum, DateTime, ForeignKey, Text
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
    # VDA5050 errors[].errorDescription 원문을 그대로 보관.
    # 같은 reason 이어도 발생 맥락이 다를 수 있어 사람이 읽을 수 있는 설명을 함께 저장한다.
    description = Column(Text, nullable=True)
    occurred_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)