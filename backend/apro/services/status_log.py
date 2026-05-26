"""robot_status_log INSERT 헬퍼.

robot.status 가 변경되는 모든 경로(state_handler / connection_handler /
estop·resume 라우터) 가 같은 함수를 호출해 시계열 로그를 적재한다.

ON CONFLICT DO NOTHING 으로 동일 (time, robot_id) 중복 INSERT 시도 시
조용히 통과한다 (QoS 1 재전송 등).
"""
from datetime import datetime
from typing import Optional

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from models.robot_status_log import RobotStatusLog


def insert_status_log(
    db: Session,
    robot_id: int,
    status: str,
    task_id: Optional[int],
    at: datetime,
) -> None:
    """robot_status_log 에 상태 변경 한 행을 INSERT 한다.

    Args:
        db: SQLAlchemy 세션 (호출부의 트랜잭션에 합류)
        robot_id: robot.id
        status: robot.status enum 값 (호출부에서 검증된 값)
        task_id: 상태 전환 시점에 수행 중이던 robot_task.id (없으면 None)
        at: 상태 전환 시각 (timezone-aware datetime)
    """
    stmt = (
        pg_insert(RobotStatusLog)
        .values(
            time=at,
            robot_id=robot_id,
            status=status,
            task_id=task_id,
        )
        .on_conflict_do_nothing(index_elements=["time", "robot_id"])
    )
    db.execute(stmt)
