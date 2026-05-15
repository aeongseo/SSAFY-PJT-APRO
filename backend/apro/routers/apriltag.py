from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from models.apriltag import Apriltag
from schemas.apriltag import AprilTagItem, AprilTagListResponse
from schemas.enums import AprilTagZone
from services.auth import require_admin

# AprilTag 맵 — 어드민 대시보드 초기화 1회 호출용. 키오스크는 사용 안 함 (INFRA-292).
router = APIRouter(
    prefix="/api/v1/apriltags",
    tags=["apriltags"],
    dependencies=[Depends(require_admin)],
)


@router.get("", response_model=AprilTagListResponse)
def list_apriltags(
    zone: Optional[AprilTagZone] = Query(
        None, description="zone 필터 (entry | slot | exit | standby)"
    ),
    db: Session = Depends(get_db),
):
    """AprilTag 전체 맵 (프론트 맵 초기화 1회 호출)."""
    query = db.query(Apriltag)
    if zone:
        query = query.filter(Apriltag.zone == zone)

    tags = query.order_by(Apriltag.id.asc()).all()
    items = [
        AprilTagItem(id=t.id, pos_x=t.pos_x, pos_y=t.pos_y, zone=t.zone)
        for t in tags
    ]
    return AprilTagListResponse(items=items)
