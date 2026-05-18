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
"""

import json
import logging
from datetime import datetime, timezone

from database import SessionLocal
from models.robot import Robot
from services.events import emit_robot_status_changed_threadsafe
from services.status_log import insert_status_log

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

    connection 페이로드를 파싱해 robot.status 를 갱신하고 WebSocket 으로 브로드캐스트한다.
      - connected=false (LWT 포함) → robot.status = "offline"
      - connected=true             → robot.status = "idle" (offline 상태였던 경우만)
    DB commit 성공 후 robot:{id}:status 채널로 상태 변경을 push 한다.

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

    # ── DB 반영 ────────────────────────────────────────────────────────────────
    # connected=false → robot.status = offline / connected=true → idle 복구.
    # 트랜잭션 실패 시 외부 부수효과(WebSocket 브로드캐스트)를 막기 위해 변경 정보만
    # 모아두고, 실제 발행은 commit 성공 후에 수행한다 (state_handler 와 동일 패턴).
    db = SessionLocal()
    status_change: tuple[int, str] | None = None
    try:
        status_change = _apply_connection_status(db, robot_code, connected)
        # 상태가 실제로 변경됐다면 시계열 로그에 적재.
        # connection 페이로드엔 task_id 정보가 없어 None 으로 기록.
        if status_change is not None:
            sc_robot_id, sc_status = status_change
            insert_status_log(
                db,
                robot_id=sc_robot_id,
                status=sc_status,
                task_id=None,
                at=datetime.now(timezone.utc),
            )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("[connection] DB 업데이트 실패 | robot=%s", robot_code)
        return
    finally:
        db.close()

    # ── WebSocket 브로드캐스트 (commit 후) ─────────────────────────────────────
    # status 변경이 실제로 발생한 경우에만 robot:{id}:status 채널로 푸시한다.
    # 이 핸들러는 run_in_executor 스레드에서 실행되므로 threadsafe 버전을 사용한다
    # (내부에서 run_coroutine_threadsafe 로 메인 이벤트 루프에 broadcast 를 스케줄).
    # task_id 는 connection 페이로드에 없으므로 None 으로 둔다 — state 토픽이
    # 곧이어 currentTaskId 를 푸시하므로 클라이언트는 그 시점에 task_id 를 받는다.
    if status_change is not None:
        rid, new_status = status_change
        emit_robot_status_changed_threadsafe(app, rid, new_status, None)

        # ── ONLINE 복구 시 재발행 + 조건부 stopPause ──────────────────────────
        # _apply_connection_status 가 offline→idle 전이를 반환했을 때만 트리거.
        # 미완(pending/in_progress) order 를 같은 (orderId, orderUpdateId) 로
        # 재발행해 로봇이 끊김 없이 이어서 처리하도록 한다. 자체 pause 해제용
        # stopPause 도 함께 발행하되, 운영자 의도 estop 인 경우는 생략한다.
        if new_status == "idle":
            # 순환 import 방지 위해 함수 내부에서 지연 import.
            from services.reconnect_recovery import schedule_recovery_threadsafe
            schedule_recovery_threadsafe(app, rid)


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


def _apply_connection_status(db, robot_code: str, connected: bool) -> tuple[int, str] | None:
    """
    connection 페이로드의 connected 값을 robot.status 컬럼에 반영한다.

    동작:
      - connected=False (LWT 포함) → robot.status = "offline"
      - connected=True             → 투두 4에서 idle 복구 로직을 추가한다 (현재는 no-op).

    설계 메모:
      - 미등록 robot_code 는 경고만 남기고 DB 를 건드리지 않는다 (FK 위반·잘못된 row 생성 방지).
      - 이미 동일한 status 면 UPDATE 를 건너뛴다 (불필요한 쓰기·이벤트 중복 방지).

    Returns:
        실제로 status 가 변경된 경우 (robot_id, new_status). 그 외 None.
        반환값은 투두 5에서 WebSocket 브로드캐스트 트리거로 사용된다.
    """
    robot = db.query(Robot).filter(Robot.robot_code == robot_code).first()
    if robot is None:
        logger.warning("[connection] 미등록 로봇 | robot_code=%s", robot_code)
        return None

    if not connected:
        # ── 오프라인 전이 ─────────────────────────────────────────────────────
        # 브로커가 LWT 를 발행했거나 로봇이 명시적으로 OFFLINE 을 보냈을 때.
        # estop 등 다른 상태였더라도 물리적 연결이 끊긴 시점부터는 offline 이 우선이다.
        new_status = "offline"
        if robot.status == new_status:
            # 이미 offline 이면 추가 작업 없음 (중복 LWT 방어).
            return None

        old_status = robot.status
        robot.status = new_status
        logger.info(
            "[connection] robot.status 업데이트 | robot=%s %s→%s (LWT/offline)",
            robot_code, old_status, new_status,
        )
        return (robot.id, new_status)

    # ── 온라인 복구 ───────────────────────────────────────────────────────────
    # connected=True 는 로봇이 브로커에 (재)접속했음을 의미한다.
    # 기존 상태가 offline 이었을 때만 idle 로 되돌린다.
    #
    # 다른 상태(예: moving, lifting, estop)였다면 그 값은 직전 state 토픽에서
    # 셋팅된 실제 로봇 상태이므로 connection 한 통으로 덮어쓰면 안 된다.
    # 로봇이 재연결 직후 곧바로 state 토픽을 다시 발행하므로, 정상 상태 복구는
    # state 핸들러가 처리하도록 위임한다. 여기서는 offline 잠금 해제 역할만 담당한다.
    if robot.status != "offline":
        # 이미 정상 상태 → 중복 ONLINE 메시지이거나 retain 메시지 재수신. UPDATE 불필요.
        return None

    new_status = "idle"
    old_status = robot.status
    robot.status = new_status
    logger.info(
        "[connection] robot.status 복구 | robot=%s %s→%s (online)",
        robot_code, old_status, new_status,
    )
    return (robot.id, new_status)
