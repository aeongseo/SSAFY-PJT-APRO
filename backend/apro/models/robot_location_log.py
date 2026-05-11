"""로봇 위치 시계열 로그.

VDA5050 state 메시지의 agvPosition을 시계열로 저장한다.
TimescaleDB의 hypertable로 운영되며 (time, robot_id) 복합 PK 구조이다.
"""
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer

from models.base import Base


class RobotLocationLog(Base):
    __tablename__ = "robot_location_log"

    # TimescaleDB hypertable의 파티션 기준 컬럼. create_hypertable로 변환된다.
    time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    robot_id = Column(
        Integer,
        ForeignKey("robot.id"),
        primary_key=True,
        nullable=False,
    )

    pos_x = Column(Float, nullable=False)
    pos_y = Column(Float, nullable=False)
    heading = Column(Float, nullable=False)
