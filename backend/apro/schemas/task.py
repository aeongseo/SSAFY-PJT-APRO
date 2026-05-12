"""태스크 조회/취소 API 요청·응답 스키마.

포함 API:
  - 4-1 GET   /api/v1/tasks                 (TaskListResponse)
  - 4-2 GET   /api/v1/tasks/{task_id}       (TaskDetailResponse)
  - 4-3 PATCH /api/v1/tasks/{task_id}/cancel (TaskCancelResponse)
"""
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel

from schemas.enums import AprilTagZone, TaskStatus, TaskType


class TaskItem(BaseModel):
    """태스크 목록 응답의 단일 항목 (명세 4-1 items[])."""

    task_id: int          # RobotTask.id
    robot_id: int         # 할당된 로봇 id
    # record_id 는 standby 태스크의 경우 NULL 일 수 있다.
    # 명세상 필수(O)로 표기돼 있지만 실제 DB 스키마는 nullable 이므로 Optional 로 둔다.
    record_id: Optional[int] = None
    task_type: TaskType   # move | lift | lower
    seq: int              # 수행 순서
    priority: int         # 우선순위 (현재 모델에는 없으나 명세상 응답 필드. 기본 0 으로 채움)
    status: TaskStatus    # pending | in_progress | done | cancelled


class TaskListResponse(BaseModel):
    """GET /api/v1/tasks 응답 본문"""

    items: List[TaskItem]


class PathPoint(BaseModel):
    """이동 경로 좌표 단일 포인트"""

    pos_x: float
    pos_y: float


class TaskDetailResponse(BaseModel):
    """GET /api/v1/tasks/{task_id} 응답 본문

    path 는 이동(move) 태스크가 아닐 때 None 일 수 있고,
    completed_at 은 아직 완료되지 않은 태스크일 때 None.
    """

    task_id: int
    robot_id: int
    task_type: TaskType
    status: TaskStatus
    # destination 은 명세상 필수(O) 지만 DB 스키마는 nullable.
    # lift / lower 처럼 목적지가 의미 없는 태스크가 있을 수 있어 Optional 로 노출한다.
    destination: Optional[AprilTagZone] = None
    path: Optional[List[PathPoint]] = None
    started_at: Optional[datetime] = None  # 아직 시작 전(pending) 이면 null
    completed_at: Optional[datetime] = None  # 미완료 시 null


class TaskCancelResponse(BaseModel):
    """PATCH /api/v1/tasks/{task_id}/cancel 응답 본문

    형태: {"task_id": 1, "status": "cancelled"}
    status 를 Literal 로 고정해 라우터가 다른 값으로 응답하는 실수를 차단한다.
    """

    task_id: int
    status: Literal["cancelled"]
