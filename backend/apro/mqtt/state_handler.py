"""
VDA5050 state 토픽 메시지 수신 처리기.

로봇이 uagv/v2/apro/{robot_code}/state 토픽으로 보내는 상태 페이로드를 파싱하고
DB에 반영하는 모든 처리를 이 모듈에서 담당한다.

state 페이로드 주요 필드:
  headerId       : 메시지 일련번호 (Int)
  timestamp      : 메시지 생성 시각 (ISO 8601 String)
  serialNumber   : 로봇 식별 코드 (예: "robot1")
  agvPosition    : 실시간 좌표 {x, y, theta, mapId, positionInitialized}
  robotStatus    : 로봇 상태 (idle | moving | moving_done | ... | estop)
  currentTaskId  : 현재 수행 중인 태스크 ID (Int, 없으면 null)
  lastAck        : 마지막 태스크 응답 {taskId, ackType("received"|"done"), timestamp}
  errors         : 장애 정보 배열 [{errorType, errorLevel, errorDescription, taskId}]
"""

import json
import logging

logger = logging.getLogger(__name__)


def handle_state_message(app, robot_code: str, raw_payload: bytes) -> None:
    """
    state 토픽으로 수신된 메시지를 파싱한다.

    aiomqtt는 비동기 컨텍스트에서 호출되지만 이 함수는 동기 SQLAlchemy 세션을
    사용하므로 run_in_executor 로 별도 스레드에서 호출된다.

    Args:
        app        : FastAPI 앱 인스턴스 (app.state.redis 등 접근용)
        robot_code : 토픽에서 추출한 로봇 식별자 (예: "robot1")
        raw_payload: MQTT 메시지 바이트 페이로드
    """
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError:
        logger.warning("[state] JSON 파싱 실패 | robot=%s payload=%s", robot_code, raw_payload)
        return

    # ── 위치 파싱 (agvPosition 객체) ──────────────────────────────────────────
    # 대시보드 WebSocket 전송용 좌표. robot 테이블에는 저장하지 않는다.
    # robot.current_node_id 는 move 태스크 완료 시 경로의 마지막 apriltag_id 로 갱신된다.
    agv_position = payload.get("agvPosition") or {}
    pos_x     = agv_position.get("x")
    pos_y     = agv_position.get("y")
    pos_theta = agv_position.get("theta")

    # ── 로봇 상태 및 현재 태스크 파싱 ─────────────────────────────────────────
    robot_status    = payload.get("robotStatus")
    current_task_id = payload.get("currentTaskId")

    # ── 마지막 태스크 ACK 파싱 ────────────────────────────────────────────────
    last_ack    = payload.get("lastAck") or {}
    ack_task_id = last_ack.get("taskId")
    ack_type    = last_ack.get("ackType")  # "received" | "done"

    # ── 장애 정보 파싱 ────────────────────────────────────────────────────────
    errors = payload.get("errors") or []

    logger.info(
        "[state] 수신 | robot=%s status=%s pos=(%.2f,%.2f) task_id=%s ack=%s/%s errors=%d",
        robot_code,
        robot_status,
        pos_x or 0.0,
        pos_y or 0.0,
        current_task_id,
        ack_task_id,
        ack_type,
        len(errors),
    )
