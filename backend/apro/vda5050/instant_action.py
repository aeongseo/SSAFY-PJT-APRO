"""
VDA5050 instantAction 페이로드 생성 모듈.

instantAction은 로봇이 현재 실행 중인 order와 무관하게 즉시 처리하는 명령이다.
E-stop(startPause)과 Resume(stopPause)이 대표적인 사용 예다.

토픽 형식: uagv/v2/apro/{robot_code}/instantAction
"""

import json
import uuid
from datetime import datetime, timezone


def _now_iso8601() -> str:
    """현재 UTC 시각을 VDA5050 표준 timestamp 형식으로 반환한다."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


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
    payload = {
        "headerId": header_id,
        "timestamp": _now_iso8601(),
        "version": "2.0.0",
        "manufacturer": "apro",
        "serialNumber": serial_number,
        "instantActions": [
            {
                "actionId": str(uuid.uuid4()),
                "actionType": "startPause",   # E-stop
                "blockingType": "HARD",        # 이동 완전 차단
                "actionParameters": [],
            }
        ],
    }
    return json.dumps(payload)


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
    payload = {
        "headerId": header_id,
        "timestamp": _now_iso8601(),
        "version": "2.0.0",
        "manufacturer": "apro",
        "serialNumber": serial_number,
        "instantActions": [
            {
                "actionId": str(uuid.uuid4()),
                "actionType": "stopPause",    # Resume
                "blockingType": "HARD",        # resume 완료 후 이동 재개
                "actionParameters": [],
            }
        ],
    }
    return json.dumps(payload)
