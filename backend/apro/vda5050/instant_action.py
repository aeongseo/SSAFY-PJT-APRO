"""
VDA5050 instantAction 메시지의 Pydantic 모델 정의 및 페이로드 생성.

instantAction은 로봇이 현재 실행 중인 order와 무관하게 즉시 처리하는 명령이다.
E-stop(startPause)과 Resume(stopPause)이 대표적인 사용 예다.

토픽 형식: uagv/v2/apro/{robot_code}/instantAction
페이로드 계층 구조:
  VDA5050InstantAction
    ├── 공통 헤더 (headerId, timestamp, version, manufacturer, serialNumber)
    └── instantActions: list[InstantActionItem]
          ├── actionId        : UUID (인스턴스 식별자)
          ├── actionType      : "startPause" | "stopPause"
          ├── blockingType    : "HARD"
          └── actionParameters: []
"""

import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from vda5050.schemas import MANUFACTURER, PROTOCOL_VERSION


# ── 하위 모델 ─────────────────────────────────────────────────────────────────

class InstantActionItem(BaseModel):
    """
    instantAction 메시지에 포함되는 단일 액션.

    actionId는 동일 명령의 중복 수신 여부를 로봇이 판단할 때 사용하므로
    매 발행마다 UUID를 새로 생성한다.
    blockingType "HARD"는 액션이 완료될 때까지 로봇 이동을 완전히 차단한다.
    """
    # 액션 인스턴스를 고유하게 식별하는 UUID 문자열
    actionId: str
    # startPause: E-stop(긴급 정지), stopPause: Resume(정지 해제)
    actionType: Literal["startPause", "stopPause"]
    # HARD: 액션 완료 전까지 이동 금지
    blockingType: Literal["HARD", "SOFT", "NONE"]
    # E-stop/Resume은 파라미터 없음
    actionParameters: list = Field(default_factory=list)

    model_config = {"frozen": True}


# ── 최상위 모델 ───────────────────────────────────────────────────────────────

class VDA5050InstantAction(BaseModel):
    """
    VDA5050 instantAction 메시지 루트 모델.

    order와 동일한 공통 헤더를 사용한다.
    instantActions 리스트에 하나 이상의 액션을 담아 발행한다.
    """
    # ── VDA5050 공통 헤더 ─────────────────────────────────────────────────────
    headerId: int = Field(ge=0)
    timestamp: str
    version: Literal["2.0.0"] = PROTOCOL_VERSION
    manufacturer: Literal["apro"] = MANUFACTURER
    serialNumber: str

    # ── instantAction 전용 필드 ───────────────────────────────────────────────
    instantActions: list[InstantActionItem] = Field(min_length=1)

    def to_mqtt_payload(self) -> str:
        """MQTT 발행용 JSON 문자열로 직렬화한다."""
        return self.model_dump_json()


# ── 헬퍼 ─────────────────────────────────────────────────────────────────────

def _now_iso8601() -> str:
    """현재 UTC 시각을 VDA5050 표준 timestamp 형식으로 반환한다."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# ── 팩토리 함수 ───────────────────────────────────────────────────────────────

def build_estop_payload(serial_number: str, header_id: int) -> str:
    """
    E-stop 명령 페이로드를 JSON 문자열로 생성한다.

    actionType "startPause": 로봇에게 즉시 정지를 지시한다.
    blockingType "HARD": 액션 완료 전까지 다른 이동 명령을 완전히 차단한다.

    Args:
        serial_number: 로봇 일련번호 (예: "robot1")
        header_id    : next_header_id()로 생성한 단조 증가 정수

    Returns:
        MQTT 발행용 JSON 문자열
    """
    action = VDA5050InstantAction(
        headerId=header_id,
        timestamp=_now_iso8601(),
        serialNumber=serial_number,
        instantActions=[
            InstantActionItem(
                actionId=str(uuid.uuid4()),
                actionType="startPause",
                blockingType="HARD",
            )
        ],
    )
    return action.to_mqtt_payload()


def build_resume_payload(serial_number: str, header_id: int) -> str:
    """
    Resume 명령 페이로드를 JSON 문자열로 생성한다.

    actionType "stopPause": E-stop으로 정지된 로봇에게 운행 재개를 지시한다.
    blockingType "HARD": resume 처리가 완료된 후 이동을 재개하도록 한다.

    Args:
        serial_number: 로봇 일련번호 (예: "robot1")
        header_id    : next_header_id()로 생성한 단조 증가 정수

    Returns:
        MQTT 발행용 JSON 문자열
    """
    action = VDA5050InstantAction(
        headerId=header_id,
        timestamp=_now_iso8601(),
        serialNumber=serial_number,
        instantActions=[
            InstantActionItem(
                actionId=str(uuid.uuid4()),
                actionType="stopPause",
                blockingType="HARD",
            )
        ],
    )
    return action.to_mqtt_payload()
