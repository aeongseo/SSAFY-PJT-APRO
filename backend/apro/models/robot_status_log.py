"""로봇 상태 시계열 로그.

VDA5050 state 메시지에서 robot.status 가 변경될 때마다 한 행씩 적재된다.
TimescaleDB hypertable 로 운영되며 (time, robot_id) 복합 PK 구조이다.
status 변경 시점만 기록하므로 robot_location_log 보다 행 증가 속도가 훨씬 느리다.
"""
from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String

from models.base import Base


class RobotStatusLog(Base):
    __tablename__ = "robot_status_log"

    # TimescaleDB hypertable 의 파티션 기준 컬럼. create_hypertable 로 변환된다.
    time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    robot_id = Column(
        Integer,
        ForeignKey("robot.id"),
        primary_key=True,
        nullable=False,
    )

    # robot.status enum 과 동일한 값을 저장한다.
    # 별도 enum 컬럼으로 두면 enum 변경 시 robot / robot_status_log 두 곳을 동기화해야 하므로
    # 문자열로 둔다. BE 가 INSERT 전에 _VALID_ROBOT_STATUSES 로 검증한다.
    status = Column(String(20), nullable=False)
    # 상태 전환 시점에 수행 중이던 태스크 id. 없으면 null.
    task_id = Column(Integer, ForeignKey("robot_task.id"), nullable=True)

    # /history 등 robot_id 단일 필터 + 시간 정렬 쿼리 가속용.
    # PK 가 (time, robot_id) 순이라 robot_id 단독 조건에는 prefix 가 안 맞아
    # hypertable 전체 chunk 스캔이 발생할 수 있다.
    __table_args__ = (
        Index(
            "ix_robot_status_log_robot_time",
            "robot_id",
            "time",
        ),
    )
