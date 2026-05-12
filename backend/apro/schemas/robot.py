"""로봇 조회 API 응답 스키마 (API 명세 3-1, 3-2)."""
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel

from schemas.enums import RobotStatus, TaskStatus, TaskType


class RobotItem(BaseModel):
    """로봇 목록 응답의 단일 항목.

    명세 3-1의 items[] 요소 구조와 1:1 매핑된다.
    """

    robot_id: int       # Robot.id
    robot_code: str     # Robot.robot_code (예: "ROBOT-01")
    status: RobotStatus  # Robot.status (Literal 검증)


class RobotListResponse(BaseModel):
    """GET /api/v1/robots 응답 본문.

    명세상 최상위 객체는 items 배열 단일 키 구조이다.
    """

    items: List[RobotItem]


class CurrentTask(BaseModel):
    """현재 진행 중(in_progress)인 태스크 요약.

    명세 3-2의 current_task 객체 구조에 대응한다.
    """

    task_id: int                       # RobotTask.id
    task_type: TaskType                # move / lift / lower
    destination: Optional[str] = None  # RobotTask.destination (lift/lower 등은 null 가능)
    status: TaskStatus                 # 항상 "in_progress" 가 들어오지만 enum 으로 노출


class LastLocation(BaseModel):
    """robot_location_log 의 최신 1건 (명세 3-2의 last_location)."""

    pos_x: float
    pos_y: float
    heading: float
    time: datetime  # ISO 8601 직렬화 (Pydantic 기본 동작)


class RobotDetailResponse(BaseModel):
    """GET /api/v1/robots/{robot_id} 응답 본문 (명세 3-2).

    current_task 는 명세상 "없을 시 빈 객체 {}" 를 요구하므로
    CurrentTask 와 빈 dict 를 모두 허용하는 Union 타입을 사용한다.
    last_location 은 위치 로그가 없는 신규 로봇을 대비해 Optional 로 둔다.
    """

    robot_id: int
    robot_code: str
    status: RobotStatus
    current_task: Union[CurrentTask, Dict[str, Any]]
    last_location: Optional[LastLocation]
