"""로봇 조회 API 응답 스키마 (API 명세 3-1, 3-2)."""
from typing import List

from pydantic import BaseModel

from schemas.enums import RobotStatus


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
