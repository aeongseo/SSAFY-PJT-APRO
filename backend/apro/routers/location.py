from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.robot import Robot
from models.robot_location_log import RobotLocationLog
from schemas.location import (
    LocationHistoryItem,
    LocationHistoryResponse,
    LocationLatestResponse,
)
from services.auth import require_admin

# 위치/궤적 조회 — 어드민 전용 (INFRA-292).
# 실시간 로봇 위치는 운영 정보. WS 스트림은 별도 인증 (Bearer query token, INFRA-292 후속).
router = APIRouter(
    prefix="/api/v1/robots",
    tags=["robot-location"],
    dependencies=[Depends(require_admin)],
)


@router.get("/{robot_id}/location/latest", response_model=LocationLatestResponse)
def get_latest_location(robot_id: int, db: Session = Depends(get_db)):
    """로봇의 최신 위치 1건."""
    if not db.query(Robot.id).filter(Robot.id == robot_id).first():
        raise HTTPException(status_code=404, detail="robot not found")

    latest = (
        db.query(RobotLocationLog)
        .filter(RobotLocationLog.robot_id == robot_id)
        .order_by(RobotLocationLog.time.desc())
        .first()
    )
    if not latest:
        raise HTTPException(status_code=404, detail="location not found")

    return LocationLatestResponse(
        pos_x=latest.pos_x,
        pos_y=latest.pos_y,
        heading=latest.heading,
        time=latest.time,
    )


@router.get("/{robot_id}/location/history", response_model=LocationHistoryResponse)
def get_location_history(
    robot_id: int,
    from_: Optional[datetime] = Query(None, alias="from", description="시작 시각 (ISO 8601)"),
    to: Optional[datetime] = Query(None, description="종료 시각 (ISO 8601)"),
    limit: int = Query(100, ge=1, le=1000, description="최대 반환 건수"),
    db: Session = Depends(get_db),
):
    """로봇 위치 시계열 이력."""
    if not db.query(Robot.id).filter(Robot.id == robot_id).first():
        raise HTTPException(status_code=404, detail="robot not found")

    query = db.query(RobotLocationLog).filter(RobotLocationLog.robot_id == robot_id)
    if from_:
        query = query.filter(RobotLocationLog.time >= from_)
    if to:
        query = query.filter(RobotLocationLog.time <= to)

    rows = query.order_by(RobotLocationLog.time.asc()).limit(limit).all()

    items = [
        LocationHistoryItem(
            time=r.time,
            pos_x=r.pos_x,
            pos_y=r.pos_y,
            heading=r.heading,
        )
        for r in rows
    ]
    return LocationHistoryResponse(robot_id=robot_id, items=items)
