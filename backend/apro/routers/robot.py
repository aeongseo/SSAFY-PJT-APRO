"""로봇 조회 REST API 라우터 (명세 3-1, 3-2).

엔드포인트 prefix 는 명세 규칙대로 /api/v1 로 시작한다.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.robot import Robot
from models.robot_location_log import RobotLocationLog
from models.robot_task import RobotTask
from schemas.enums import RobotStatus
from schemas.robot import (
    CurrentTask,
    LastLocation,
    RobotDetailResponse,
    RobotItem,
    RobotListResponse,
)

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
    """전체 로봇 상태 목록

    현재 등록된 로봇들의 목록과 각각의 상태 정보를 조회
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


@router.get("/{robot_id}", response_model=RobotDetailResponse)
def get_robot(robot_id: int, db: Session = Depends(get_db)):
    """로봇 상세 조회
    
    특정 로봇의 현재 상태, 수행 중인 태스크 및 마지막 보고된 위치 정보를 조회
    """
    # 1) 로봇 존재 여부 확인. 없으면 404.
    robot = db.query(Robot).filter(Robot.id == robot_id).first()
    if not robot:
        raise HTTPException(status_code=404, detail="robot not found")

    # 2) 진행 중인 태스크 조회.
    # 디스패처 정책상 동시에 in_progress 가 2건 이상이 되는 일은 없지만,
    # 방어적으로 가장 최근 id 1건만 사용한다.
    in_progress_task = (
        db.query(RobotTask)
        .filter(
            RobotTask.robot_id == robot.id,
            RobotTask.status == "in_progress",
        )
        .order_by(RobotTask.id.desc())
        .first()
    )

    if in_progress_task:
        current_task = CurrentTask(
            task_id=in_progress_task.id,
            task_type=in_progress_task.task_type,
            destination=in_progress_task.destination,
            status=in_progress_task.status,
        )
    else:
        # 명세상 진행 중인 태스크가 없을 때는 빈 객체 {} 를 그대로 반환.
        current_task = {}

    # 3) 마지막 보고된 위치.
    # robot_location_log 는 (time, robot_id) hypertable 이고
    # ix_robot_location_log_robot_time 인덱스 덕분에 단일 로봇의 최신 1건 조회가 빠르다.
    latest_loc = (
        db.query(RobotLocationLog)
        .filter(RobotLocationLog.robot_id == robot.id)
        .order_by(RobotLocationLog.time.desc())
        .first()
    )
    last_location = (
        LastLocation(
            pos_x=latest_loc.pos_x,
            pos_y=latest_loc.pos_y,
            heading=latest_loc.heading,
            time=latest_loc.time,
        )
        if latest_loc
        else None
    )

    return RobotDetailResponse(
        robot_id=robot.id,
        robot_code=robot.robot_code,
        status=robot.status,
        current_task=current_task,
        last_location=last_location,
    )
