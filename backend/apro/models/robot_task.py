from sqlalchemy import Column, Integer, String, Enum, JSON, ForeignKey, DateTime, UniqueConstraint
from sqlalchemy.sql import func
from models.base import Base

class RobotTask(Base):
    __tablename__ = "robot_task"

    # (record_id, seq) 복합 UNIQUE.
    # 한 주차 기록(record_id)에 대해 동일 seq 의 태스크가 두 번 생성되는 것을
    # DB 레벨에서 차단한다. record_id 가 NULL 인 standby 태스크는 Postgres 기본
    # 동작상 NULL 끼리 충돌하지 않으므로 영향 없다.
    __table_args__ = (
        UniqueConstraint("record_id", "seq", name="uq_robot_task_record_seq"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    robot_id = Column(Integer, ForeignKey("robot.id"), nullable=False)
    record_id = Column(Integer, ForeignKey("parking_record.id"), nullable=True)

    task_type = Column(Enum("move", "lift", "lower", name="task_type"), nullable=False)
    destination = Column(Enum("entry", "slot", "exit", "standby", name="destination"), nullable=True)
    seq = Column(Integer, nullable=False)
    path = Column(JSON, nullable=True)
    status = Column(Enum("pending", "in_progress", "done", "cancelled", name="task_status"), default="pending")

    # VDA5050 Order 식별자.
    # order_id        : 최초 발행 시 생성한 UUID. 경로 수정 후 재발행 시에도 동일 값을 유지한다.
    # order_update_id : 경로를 수정할 때마다 1씩 증가. 로봇은 동일 order_id에서
    #                   더 높은 order_update_id를 수신하면 경로를 교체한다.
    order_id        = Column(String(36), nullable=True)   # UUID v4 (36자)
    order_update_id = Column(Integer, default=0, nullable=False)

    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())