"""태스크 조회·취소 REST API 라우터

"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from models.robot_task import RobotTask
from schemas.enums import TaskStatus
from schemas.task import (
    TaskItem,
    TaskListResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.get("", response_model=TaskListResponse)
def list_tasks(
    # 특정 로봇의 태스크만 보고 싶을 때 사용한다. 미지정 시 전체 로봇 대상.
    robot_id: Optional[int] = Query(None, description="특정 로봇의 태스크만 필터링"),
    # status 는 TaskStatus(Literal) 로 받아 FastAPI 가 자동으로 enum 검증을 수행한다.
    # 유효하지 않은 값이 들어오면 422 로 거절된다.
    status: Optional[TaskStatus] = Query(
        None,
        description="태스크 상태 필터 (pending | in_progress | done | cancelled)",
    ),
    # 특정 주차 기록과 연관된 태스크 시퀀스(이동·리프트·이동·로워 등)를 한 번에 조회할 때 사용.
    record_id: Optional[int] = Query(None, description="특정 주차 기록과 연관된 태스크 필터"),
    db: Session = Depends(get_db),
):
    """전체 태스크 목록

    robot_id / status / record_id 의 조합 필터를 지원한다.
    정렬은 id ASC — 태스크 생성 순(=수행/예약 순)으로 노출해 운영자가
    "이 로봇/이 기록에 대해 어떤 작업이 어느 순서로 큐잉됐는지" 를 바로 확인한다.
    """
    query = db.query(RobotTask)

    # 필터는 모두 정확 일치(equal). None 이면 해당 조건 자체를 추가하지 않는다.
    if robot_id is not None:
        query = query.filter(RobotTask.robot_id == robot_id)
    if status is not None:
        query = query.filter(RobotTask.status == status)
    if record_id is not None:
        query = query.filter(RobotTask.record_id == record_id)

    tasks = query.order_by(RobotTask.id.asc()).all()

    return TaskListResponse(
        items=[
            TaskItem(
                task_id=t.id,
                robot_id=t.robot_id,
                record_id=t.record_id,
                task_type=t.task_type,
                seq=t.seq,
                # priority 컬럼이 현재 RobotTask 모델엔 없으므로 명세 호환을 위해 0 으로 고정 응답.
                # 추후 priority 필드가 도입되면 t.priority 로 교체한다.
                priority=0,
                status=t.status,
            )
            for t in tasks
        ]
    )
