from sqlalchemy import Column, Integer, Enum, JSON, ForeignKey, DateTime
from sqlalchemy.sql import func
from models.base import Base

class RobotTask(Base):
    __tablename__ = "robot_task"

    id = Column(Integer, primary_key=True, autoincrement=True)
    robot_id = Column(Integer, ForeignKey("robot.id"), nullable=False)
    record_id = Column(Integer, ForeignKey("parking_record.id"), nullable=True)

    task_type = Column(Enum("move", "lift", "lower", name="task_type"), nullable=False)
    destination = Column(Enum("entry", "slot", "exit", "standby", name="destination"), nullable=True)
    seq = Column(Integer, nullable=False)
    path = Column(JSON, nullable=True)
    status = Column(Enum("pending", "in_progress", "done", "cancelled", name="task_status"), default="pending")

    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())