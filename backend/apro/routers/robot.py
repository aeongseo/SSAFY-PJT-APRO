"""로봇 조회 REST API 라우터 (명세 3-1, 3-2).

엔드포인트 prefix 는 명세 규칙대로 /api/v1 로 시작한다.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from models.robot import Robot
from schemas.enums import RobotStatus
from schemas.robot import RobotItem, RobotListResponse

router = APIRouter(prefix="/api/v1/robots", tags=["robots"])


@router.get("", response_model=RobotListResponse)
def list_robots(
    # status 쿼리 파라미터.
    # 타입을 RobotStatus(Literal) 로 두면 FastAPI 가 enum 검증을 자동 수행해
    # 유효하지 않은 값은 422 로 거절된다.
    status: Optional[RobotStatus] = Query(
        None,
        description="로봇 상태 필터 (idle | moving | estop 등)",
    ),
    db: Session = Depends(get_db),
):
    """전체 로봇 상태 목록 (명세 3-1).

    status 쿼리가 주어지면 해당 상태의 로봇만 반환한다.
    응답 순서는 id 오름차순으로 안정화한다.
    """
    query = db.query(Robot)
    if status:
        # 정확 일치 필터
        query = query.filter(Robot.status == status)

    robots = query.order_by(Robot.id.asc()).all()

    return RobotListResponse(
        items=[
            RobotItem(
                robot_id=r.id,
                robot_code=r.robot_code,
                status=r.status,
            )
            for r in robots
        ]
    )
