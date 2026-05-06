from sqlalchemy import Column, Integer, String, Enum
from models.base import Base

class Robot(Base):
    __tablename__ = "robot"

    id = Column(Integer, primary_key=True, autoincrement=True)
    robot_code = Column(String(50), unique=True, nullable=False)
    status = Column(
        Enum(
            "idle", "moving", "moving_done",
            "lifting", "lifting_done",
            "lowering", "lowering_done",
            "estop",
            name="robot_status"
        ),
        default="idle",
        nullable=False
    )