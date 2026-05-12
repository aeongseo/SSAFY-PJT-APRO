"""긴급 로그 REST API 라우터"""
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.emergency_log import EmergencyLog
from schemas.emergency import (
    EmergencyLogItem,
    EmergencyLogListResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/emergency-logs", tags=["emergency-logs"])


@router.get("", response_model=EmergencyLogListResponse)
def list_emergency_logs(
    # 특정 로봇의 로그만 보고 싶을 때 사용. 미지정 시 전체 로봇 대상.
    robot_id: Optional[int] = Query(
        None,
        description="특정 로봇의 로그만 필터링",
    ),
    # 복구 여부 필터. true → resolved_at IS NOT NULL, false → resolved_at IS NULL.
    # None 이면 두 경우를 모두 반환한다.
    resolved: Optional[bool] = Query(
        None,
        description="복구 완료 여부 필터 (true=복구됨, false=미복구). 생략 시 전체 반환",
    ),
    # 조회 시작 시각(포함). FastAPI 가 ISO 8601 문자열을 datetime 으로 자동 파싱한다.
    from_: Optional[datetime] = Query(
        None,
        alias="from",  # 'from' 은 파이썬 예약어라 alias 로 우회한다.
        description="조회 시작 시각 (ISO 8601, occurred_at >= from)",
    ),
    # 조회 종료 시각(포함).
    to: Optional[datetime] = Query(
        None,
        description="조회 종료 시각 (ISO 8601, occurred_at <= to)",
    ),
    db: Session = Depends(get_db),
):
    """긴급 로그 목록 조회

    로봇의 긴급 정지(E-stop) 발생 이력 및 복구 상태를 조회한다.
    모든 쿼리 파라미터는 선택값이며 AND 조건으로 결합된다.
    정렬은 발생 시각(occurred_at) 내림차순으로, 최근 사고를 먼저 보여준다.
    """
    query = db.query(EmergencyLog)

    # robot_id 필터: 정확 일치.
    if robot_id is not None:
        query = query.filter(EmergencyLog.robot_id == robot_id)

    # resolved 필터: True 이면 IS NOT NULL, False 이면 IS NULL.
    # 명시적으로 None 비교 대신 is_/isnot 메서드를 써서 SQL NULL 비교 의미를 보존한다.
    if resolved is True:
        query = query.filter(EmergencyLog.resolved_at.isnot(None))
    elif resolved is False:
        query = query.filter(EmergencyLog.resolved_at.is_(None))

    # 기간 필터: occurred_at 기준. 둘 다 inclusive 로 처리해 명세 직관과 맞춘다.
    if from_ is not None:
        query = query.filter(EmergencyLog.occurred_at >= from_)
    if to is not None:
        query = query.filter(EmergencyLog.occurred_at <= to)

    # 최신 사고가 먼저 보이도록 occurred_at DESC. id DESC 는 동일 시각 tie-break 용.
    logs = query.order_by(
        EmergencyLog.occurred_at.desc(),
        EmergencyLog.id.desc(),
    ).all()

    return EmergencyLogListResponse(
        items=[
            EmergencyLogItem(
                id=log.id,
                robot_id=log.robot_id,
                reason=log.reason,
                task_id=log.task_id,
                occurred_at=log.occurred_at,
                resolved_at=log.resolved_at,
            )
            for log in logs
        ]
    )
