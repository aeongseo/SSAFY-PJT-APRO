from sqlalchemy import Column, Integer, String, Enum, ForeignKey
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
        nullable=False,
    )

    # 로봇이 현재 위치한 노드의 apriltag_id.
    # move 태스크(destination != standby) 완료 시 해당 경로의 마지막 apriltag_id 로 갱신된다.
    # 다음 job 배정 시 경로 계산의 출발 노드로 사용한다.
    current_node_id = Column(Integer, ForeignKey("apriltag.id"), nullable=True)