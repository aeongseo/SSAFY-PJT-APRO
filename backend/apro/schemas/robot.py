"""로봇 조회/제어 API 요청·응답 스키마.

포함 API:
  - 3-1 GET  /api/v1/robots                  (RobotListResponse)
  - 3-2 GET  /api/v1/robots/{robot_id}       (RobotDetailResponse)
  - 3-3 POST /api/v1/robots/{robot_id}/estop  (EstopRequest / EstopResponse)
  - 3-4 POST /api/v1/robots/{robot_id}/resume (ResumeRequest / ResumeResponse)
  - GET /api/v1/robots/{robot_id}/history    (RobotHistoryResponse)
"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field

from schemas.enums import RobotStatus, TaskStatus, TaskType


class RobotItem(BaseModel):
    """로봇 목록 응답의 단일 항목.

    명세 3-1의 items[] 요소 구조와 1:1 매핑된다.
    """

    robot_id: int       # Robot.id
    robot_code: str     # Robot.robot_code (예: "ROBOT-01")
    status: RobotStatus  # Robot.status (Literal 검증)
    # 페어 로봇 id (자기참조 FK). 페어 미설정 시 null.
    # 목록에서는 식별자만 노출하고, 상세에서는 robot_code 까지 함께 노출한다.
    pair_robot_id: Optional[int] = None


class RobotListResponse(BaseModel):
    """GET /api/v1/robots 응답 본문.

    명세상 최상위 객체는 items 배열 단일 키 구조이다.
    """

    items: List[RobotItem]


class CurrentTask(BaseModel):
    """현재 진행 중(in_progress)인 태스크 요약.

    명세 3-2의 current_task 객체 구조에 대응한다. RecordTaskItem 과 핵심 필드를
    공유하되, 시계열(started_at/completed_at) 은 다른 API 에서 책임지므로 제외.
    """

    task_id: int                       # RobotTask.id
    task_type: TaskType                # move / lift / lower
    destination: Optional[str] = None  # RobotTask.destination (lift/lower 등은 null 가능)
    seq: int                           # 시나리오 내 수행 순서 (RecordTaskItem 과 동일)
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
    # 페어 로봇 정보. 페어 미설정 시 둘 다 null.
    # 관리자 UI 에서 "이 로봇의 짝: ROBOT-02" 처럼 표시할 수 있도록 코드까지 함께 노출한다.
    pair_robot_id: Optional[int] = None
    pair_robot_code: Optional[str] = None


# ── E-stop / Resume ───────────────────────────────────────

# emergency_log.reason ENUM 중 사용자가 수동으로 트리거할 수 있는 값.
# 명세 3-3 상 reason 은 ENUM("manual_stop") 한 가지만 허용한다.
EstopReason = Literal["manual_stop"]


class EstopRequest(BaseModel):
    """긴급 정지 요청 바디

    reason 은 선택값이며, 누락 시 "manual_stop" 으로 처리한다.
    프론트엔드가 빈 객체 {} 를 보내도 동작하도록 Optional 로 둔다.
    """

    reason: Optional[EstopReason] = Field(
        default="manual_stop",
        description="정지 사유 (manual_stop). 생략 시 manual_stop 으로 기록한다.",
    )


class EstopResponse(BaseModel):
    """긴급 정지 응답 바디

    형태: {"robot_id": 1, "status": "estop"}
    status 를 Literal 로 고정해 라우터가 다른 값으로 응답하는 실수를 차단한다.
    """

    robot_id: int
    status: Literal["estop"]


class ResumeResponse(BaseModel):
    """긴급 정지 해제 응답 바디

    형태: {"robot_id": 1, "status": "idle"}
    resume 직후엔 다음 태스크 받기 전 상태이므로 "idle" 로 고정 응답한다.
    """

    robot_id: int
    status: Literal["idle"]


# ── 상태 이력 (GET /api/v1/robots/{robot_id}/history) ──────────────────────────

class RobotHistoryItem(BaseModel):
    """robot_status_log 의 단일 행을 응답용으로 노출.

    FE 의 RobotHistoryItem 타입과 1:1 대응한다.
    """

    time: datetime
    status: RobotStatus
    task_id: Optional[int] = None


class RobotHistoryResponse(BaseModel):
    """GET /api/v1/robots/{robot_id}/history 응답.

    items 는 BE 가 시간순(오래된 것부터)으로 정렬해 반환한다.
    프론트에서 필요하면 추가로 정렬할 수 있다.
    """

    robot_id: int
    items: List[RobotHistoryItem]
