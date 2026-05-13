"""긴급 로그 API 요청·응답 스키마.

포함 API:
  - 6-1 GET   /api/v1/emergency-logs                    (EmergencyLogListResponse)
  - 6-2 PATCH /api/v1/emergency-logs/{log_id}/resolved  (EmergencyResolveResponse)
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from schemas.enums import EmergencyReason


class EmergencyLogItem(BaseModel):
    """긴급 로그 목록 응답의 단일 항목 (명세 6-1 items[])."""

    id: int                                 # emergency_log.id
    robot_id: int                           # emergency_log.robot_id
    reason: EmergencyReason                 # 정지 사유 enum
    description: Optional[str] = None       # 사람이 읽을 수 있는 상세 (VDA5050 errorDescription)
    task_id: Optional[int] = None           # 발생 당시 진행 중 태스크 (없으면 null)
    occurred_at: datetime                   # 사고 발생 시각 (ISO 8601 직렬화)
    resolved_at: Optional[datetime] = None  # 복구 시각 (미복구 시 null)


class EmergencyLogListResponse(BaseModel):
    """GET /api/v1/emergency-logs 응답 본문 (명세 6-1).

    명세 최상위 객체는 items 배열 단일 키 구조이다.
    """

    items: List[EmergencyLogItem]


class EmergencyResolveResponse(BaseModel):
    """PATCH /api/v1/emergency-logs/{log_id}/resolved 응답 본문 (명세 6-2).

    형태: {"id": 1, "resolved_at": "2025-04-28T10:30:00Z"}
    resolved_at 은 해결 처리 직후 항상 채워서 응답하므로 Optional 이 아니다.
    """

    id: int
    resolved_at: datetime
