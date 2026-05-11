"""
VDA5050 connection 토픽 메시지 수신 처리기.

로봇이 브로커에 접속하면 connected=true 메시지를 retain/LWT 옵션과 함께 발행하고,
연결이 비정상 종료되면 브로커가 사전 등록된 LWT 페이로드(connected=false)를 대신 발행한다.
이 모듈은 그 페이로드를 파싱해 로봇 온/오프라인 판정에 사용한다.

connection 페이로드 주요 필드 (VDA5050 spec):
  headerId       : 메시지 일련번호 (Int)
  timestamp      : 메시지 생성 시각 (ISO 8601 String)
  serialNumber   : 로봇 식별 코드 (예: "robot1")
  connectionState: "ONLINE" | "OFFLINE" | "CONNECTIONBROKEN"

VDA5050 표준은 connectionState 문자열을 사용하지만 본 프로젝트의 시뮬레이터/실로봇은
boolean 필드 connected: true|false 도 함께 사용한다. 두 표기를 모두 허용해 파싱한다.

투두 단계:
  1. (완료) connection 토픽 구독 등록 (main.py)
  2. (현재) payload 파싱 → connected: bool 추출
  3. connected=false → robot.status = offline
  4. connected=true  → robot.status = idle 복구
  5. DB 반영 후 WebSocket 브로드캐스트
"""

import json
import logging

logger = logging.getLogger(__name__)


# connectionState 문자열을 boolean(connected)으로 매핑한다.
# - "ONLINE"           → True
# - "OFFLINE"          → False (정상 종료)
# - "CONNECTIONBROKEN" → False (LWT 트리거, 비정상 종료)
_CONNECTION_STATE_TO_BOOL = {
    "ONLINE": True,
    "OFFLINE": False,
    "CONNECTIONBROKEN": False,
}


def handle_connection_message(app, robot_code: str, raw_payload: bytes) -> None:
    """
    connection 토픽으로 수신된 메시지를 파싱한다.

    현재 단계(투두 2)에서는 페이로드를 파싱해 로그만 남긴다.
    DB 반영(투두 3·4)과 WebSocket 브로드캐스트(투두 5)는 다음 투두에서 연결한다.

    Args:
        app        : FastAPI 앱 인스턴스 (DB 세션·broadcast 매니저 접근용)
        robot_code : 토픽에서 추출한 로봇 식별자 (예: "robot1")
        raw_payload: MQTT 메시지 바이트 페이로드
    """
    connected = _parse_connected(robot_code, raw_payload)
    if connected is None:
        # 파싱 실패 또는 알 수 없는 형식 → 이미 _parse_connected 내부에서 경고 로그를 남긴다.
        return

    logger.info(
        "[connection] 수신 | robot=%s connected=%s",
        robot_code, connected,
    )

    # 투두 3·4·5에서 DB 업데이트와 WebSocket 브로드캐스트를 이 자리에 연결한다.


def _parse_connected(robot_code: str, raw_payload: bytes) -> bool | None:
    """
    connection 페이로드에서 온/오프라인 여부(bool)를 추출한다.

    수용 형식:
      1) {"connected": true|false, ...}            ← 프로젝트 시뮬레이터/실로봇 표기
      2) {"connectionState": "ONLINE"|"OFFLINE"|"CONNECTIONBROKEN", ...}  ← VDA5050 표준

    Returns:
        파싱된 bool. JSON 파싱 실패 또는 알 수 없는 형식이면 None.
    """
    # 1) JSON 디코딩 단계.
    #    LWT 메시지가 비어있거나 깨진 형태로 도착할 수 있어 별도 예외 처리한다.
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError:
        logger.warning(
            "[connection] JSON 파싱 실패 | robot=%s payload=%r",
            robot_code, raw_payload,
        )
        return None

    if not isinstance(payload, dict):
        # 최상위가 dict 가 아니면 VDA5050 connection 페이로드 형식이 아니다.
        logger.warning(
            "[connection] dict 가 아닌 페이로드 | robot=%s payload=%r",
            robot_code, payload,
        )
        return None

    # 2) 우선 boolean 표기(connected) 를 확인한다.
    if "connected" in payload:
        value = payload["connected"]
        if isinstance(value, bool):
            return value
        logger.warning(
            "[connection] connected 필드가 bool 이 아님 | robot=%s value=%r",
            robot_code, value,
        )
        # bool 이 아니면 connectionState 로 fallback 한다 (return 하지 않음).

    # 3) VDA5050 표준 문자열(connectionState) fallback.
    state = payload.get("connectionState")
    if isinstance(state, str):
        # 대소문자 혼용 가능성을 흡수해 upper-case 로 정규화한다.
        mapped = _CONNECTION_STATE_TO_BOOL.get(state.upper())
        if mapped is not None:
            return mapped
        logger.warning(
            "[connection] 알 수 없는 connectionState=%s | robot=%s",
            state, robot_code,
        )
        return None

    # 4) 두 표기 모두 없으면 페이로드를 해석할 방법이 없다.
    logger.warning(
        "[connection] connected/connectionState 누락 | robot=%s payload=%s",
        robot_code, payload,
    )
    return None
