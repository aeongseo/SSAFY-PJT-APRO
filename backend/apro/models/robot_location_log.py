"""로봇 위치 시계열 로그.

VDA5050 state 메시지의 agvPosition을 시계열로 저장한다.
TimescaleDB의 hypertable로 운영되며 (time, robot_id) 복합 PK 구조이다.
"""
from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, Integer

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

    # /latest, /history 등 robot_id 단일 필터 + 시간 정렬 쿼리 가속용.
    # PK가 (time, robot_id) 순이라 robot_id 단독 조건에는 prefix가 안 맞아
    # hypertable 전체 chunk 스캔이 발생할 수 있다.
    __table_args__ = (
        Index(
            "ix_robot_location_log_robot_time",
            "robot_id",
            "time",
        ),
    )
