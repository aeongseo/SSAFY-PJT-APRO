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
    EmergencyResolveResponse,
)
from services.auth import require_admin
from sqlalchemy.sql import func

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/emergency-logs", tags=["emergency-logs"])


@router.get(
    "",
    response_model=EmergencyLogListResponse,
    dependencies=[Depends(require_admin)],
)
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
                description=log.description,
                task_id=log.task_id,
                occurred_at=log.occurred_at,
                resolved_at=log.resolved_at,
            )
            for log in logs
        ]
    )


# ── 긴급 상황 복구 처리 ───────────────────────────────────────────────────────

@router.patch(
    "/{log_id}/resolved",
    response_model=EmergencyResolveResponse,
    dependencies=[Depends(require_admin)],
)
def resolve_emergency_log(log_id: int, db: Session = Depends(get_db)):
    """긴급 로그 복구 처리

    발생한 긴급 정지 로그를 확인하고 복구 완료(Resolved) 상태로 업데이트한다.
    resolved_at 컬럼에 현재 시각(DB now())을 기록한다.

    상태 코드:
      - 404 Not Found : 해당 ID의 로그가 존재하지 않을 때.
      - 409 Conflict  : 이미 resolved_at 이 채워진 로그를 다시 해결 처리하려 할 때.
    """
    # 1) 로그 존재 여부 확인. 없으면 404.
    log = db.query(EmergencyLog).filter(EmergencyLog.id == log_id).first()
    if log is None:
        raise HTTPException(
            status_code=404,
            detail="해당 ID의 긴급 로그를 찾을 수 없습니다.",
        )

    # 2) 이미 복구 처리된 로그인지 검사. 중복 처리는 409 로 거절한다.
    # resolved_at 이 채워져 있으면 이미 완료된 상태이므로 멱등성 보장을 위해 그대로 두고 거절.
    if log.resolved_at is not None:
        raise HTTPException(
            status_code=409,
            detail="이미 복구 처리(Resolved)가 완료된 로그입니다.",
        )

    # 3) resolved_at 을 DB 의 현재 시각(now())으로 갱신.
    # 클라이언트가 보낸 시각이 아니라 서버/DB 시각을 권위 있게 사용한다.
    log.resolved_at = func.now()

    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("[resolve] DB commit 실패 | log_id=%d", log_id)
        raise HTTPException(
            status_code=500,
            detail="긴급 로그 복구 처리 중 오류가 발생했습니다.",
        )

    # commit 이후엔 SQLAlchemy 가 row 를 expire 시켜 resolved_at 이 실제 DB 값으로 재로딩된다.
    db.refresh(log)

    logger.info("[resolve] 성공 | log_id=%d resolved_at=%s", log.id, log.resolved_at)

    return EmergencyResolveResponse(id=log.id, resolved_at=log.resolved_at)
