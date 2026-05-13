"""실로봇 없이 EP-70/71/72 를 검증하기 위한 가짜 로봇 MQTT 시뮬레이터.

로봇/firmware 측 진행과 무관하게 BE → DB → WS → FE 까지의 파이프라인을
한 PC 에서 단독으로 검증·시연하기 위한 도구다.

전제:
  docker-compose up -d  (mosquitto + backend + postgres + redis 가 떠 있어야 함)
  python seed.py        (robot1·robot2 페어가 DB 에 적재돼 있어야 함)

지원 시나리오 (서브커맨드):
  online   ONLINE 발행 후 대기 → Ctrl+C 시 LWT(CONNECTIONBROKEN) 검증
  drive    state 토픽으로 위치/상태를 주기 발행 (idle→moving→idle 루프)
  estop    FATAL errors 배열로 emergency_log INSERT 트리거
  pair     robot1·robot2 동시에 drive (페어 동작 검증)

예:
  python tests/manual/fake_robot.py drive --robot robot1
  python tests/manual/fake_robot.py estop --robot robot1 --reason apriltag_timeout
  python tests/manual/fake_robot.py pair

state 페이로드 포맷은 backend/apro/mqtt/state_handler.py 가 기대하는 VDA5050
확장 형식과 동일하다. errorType / robotStatus enum 도 핸들러의 화이트리스트와 일치.
"""
import argparse
import json
import math
import signal
import sys
import threading
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

BROKER = "localhost"
PORT = 1883
KEEPALIVE = 30
MAP_ID = "apro_map"

# state_handler._VALID_ROBOT_STATUSES 와 동기
ROBOT_STATUSES = (
    "idle", "moving", "moving_done",
    "lifting", "lifting_done",
    "lowering", "lowering_done",
    "estop",
)
# state_handler._VALID_EMERGENCY_REASONS 와 동기
EMERGENCY_REASONS = (
    "sensor_error", "pair_disconnected", "alignment_failed",
    "apriltag_timeout", "path_deviation", "manual_stop",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _state_topic(robot_code: str) -> str:
    return f"uagv/v2/apro/{robot_code}/state"


def _connection_topic(robot_code: str) -> str:
    return f"uagv/v2/apro/{robot_code}/connection"


def _build_state(
    robot_code: str,
    header_id: int,
    *,
    x: float, y: float, theta: float,
    status: str,
    driving: bool = False,
    current_task_id: int | None = None,
    last_ack: dict | None = None,
    errors: list[dict] | None = None,
) -> dict:
    """state_handler 가 파싱하는 VDA5050 확장 payload 를 만든다."""
    return {
        "headerId": header_id,
        "timestamp": _now_iso(),
        "version": "2.0.0",
        "manufacturer": "apro",
        "serialNumber": robot_code,
        "agvPosition": {
            "x": x, "y": y, "theta": theta,
            "mapId": MAP_ID, "positionInitialized": True,
        },
        "driving": driving,
        "paused": False,
        "robotStatus": status,
        "currentTaskId": current_task_id,
        "lastAck": last_ack,
        "errors": errors or [],
        "nodeStates": [],
        "edgeStates": [],
    }


def _build_connection(robot_code: str, state: str, header_id: int = 0) -> dict:
    return {
        "headerId": header_id,
        "timestamp": _now_iso(),
        "version": "2.0.0",
        "manufacturer": "apro",
        "serialNumber": robot_code,
        "connectionState": state,  # ONLINE | OFFLINE | CONNECTIONBROKEN
    }


class FakeRobot:
    """단일 robot_code 로 MQTT 발행을 담당하는 가짜 로봇."""

    def __init__(self, robot_code: str, broker: str = BROKER, port: int = PORT) -> None:
        self.robot_code = robot_code
        self.client = mqtt.Client(client_id=f"fake-{robot_code}")
        # LWT 는 반드시 connect 이전에 등록한다.
        self.client.will_set(
            _connection_topic(robot_code),
            json.dumps(_build_connection(robot_code, "CONNECTIONBROKEN")),
            qos=1, retain=True,
        )
        self.client.connect(broker, port, keepalive=KEEPALIVE)
        self.client.loop_start()
        self._hid = 0
        self.publish_online()

    def _next_hid(self) -> int:
        self._hid += 1
        return self._hid

    def publish_online(self) -> None:
        self.client.publish(
            _connection_topic(self.robot_code),
            json.dumps(_build_connection(self.robot_code, "ONLINE", self._next_hid())),
            qos=1, retain=True,
        )
        print(f"[{self.robot_code}] ONLINE 발행")

    def publish_offline(self) -> None:
        """정상 종료 — LWT 대신 OFFLINE 으로 마감."""
        self.client.publish(
            _connection_topic(self.robot_code),
            json.dumps(_build_connection(self.robot_code, "OFFLINE", self._next_hid())),
            qos=1, retain=True,
        )

    def publish_state(self, **kwargs) -> None:
        payload = _build_state(self.robot_code, self._next_hid(), **kwargs)
        self.client.publish(_state_topic(self.robot_code), json.dumps(payload), qos=1)

    def close(self, graceful: bool = True) -> None:
        if graceful:
            self.publish_offline()
            time.sleep(0.2)
            self.client.loop_stop()
            self.client.disconnect()
        else:
            # loop_stop / disconnect 없이 빠져나가 LWT 발행 유도.
            print(f"[{self.robot_code}] LWT 검증 — disconnect 생략")


def scenario_online(robot_code: str, hold: int) -> None:
    """ONLINE 발행 → hold 초 대기 → Ctrl+C 시 LWT, 정상 종료 시 OFFLINE."""
    fake = FakeRobot(robot_code)
    print(f"[{robot_code}] {hold}초 대기. Ctrl+C 강제 종료로 LWT 검증 가능.")
    try:
        time.sleep(hold)
        fake.close(graceful=True)
        print(f"[{robot_code}] 정상 OFFLINE 종료")
    except KeyboardInterrupt:
        fake.close(graceful=False)


def _drive_loop(fake: FakeRobot, stop: threading.Event, period: float) -> None:
    """idle → moving (1 바퀴 원 운동) → moving_done → idle 을 반복.

    위치는 (1.5, 2.5) 중심 반지름 1.0 원 위를 움직인다. 좌표값은
    robot_location_log INSERT 와 WebSocket push 가 잘 도는지만 확인하는 용도.
    """
    center_x, center_y = 1.5, 2.5
    radius = 1.0
    steps_per_lap = 40

    while not stop.is_set():
        fake.publish_state(
            x=center_x + radius, y=center_y, theta=0.0,
            status="idle", driving=False,
        )
        if stop.wait(period * 2):
            return

        for i in range(steps_per_lap):
            if stop.is_set():
                return
            phi = (2 * math.pi) * i / steps_per_lap
            fake.publish_state(
                x=center_x + radius * math.cos(phi),
                y=center_y + radius * math.sin(phi),
                theta=phi,
                status="moving", driving=True,
            )
            if stop.wait(period):
                return

        fake.publish_state(
            x=center_x + radius, y=center_y, theta=0.0,
            status="moving_done", driving=False,
        )
        if stop.wait(period * 2):
            return


def scenario_drive(robot_code: str, period: float) -> None:
    fake = FakeRobot(robot_code)
    stop = threading.Event()

    def _sig(*_):
        stop.set()
    signal.signal(signal.SIGINT, _sig)

    print(f"[{robot_code}] drive 시작 (period={period}s). Ctrl+C 로 종료.")
    try:
        _drive_loop(fake, stop, period)
    finally:
        fake.close(graceful=True)
        print(f"[{robot_code}] drive 종료")


def scenario_estop(robot_code: str, reason: str, hold: int) -> None:
    """FATAL errors 페이로드 1회 발행 → hold 초 후 errors=[] 로 자동 해결 발행."""
    if reason not in EMERGENCY_REASONS:
        sys.exit(f"reason 은 다음 중 하나여야 합니다: {EMERGENCY_REASONS}")

    fake = FakeRobot(robot_code)
    try:
        # 1) FATAL 발행 — emergency_log INSERT + robotStatus=estop
        fake.publish_state(
            x=1.5, y=2.5, theta=0.0,
            status="estop", driving=False,
            errors=[{
                "errorType": reason,
                "errorLevel": "FATAL",
                "errorDescription": f"fake_robot 시연용 {reason}",
                "errorReferences": [],
            }],
        )
        print(f"[{robot_code}] FATAL 발행 ({reason}) — {hold}초 후 자동 해결")
        time.sleep(hold)

        # 2) errors=[] 로 비워서 자동 해결 트리거 (manual_stop 은 제외 — 서버 명시 해제 필요)
        fake.publish_state(
            x=1.5, y=2.5, theta=0.0,
            status="idle", driving=False, errors=[],
        )
        if reason == "manual_stop":
            print(f"[{robot_code}] manual_stop 은 자동 해결되지 않음 — /resume API 로 해제 필요")
        else:
            print(f"[{robot_code}] errors=[] 발행 — emergency_log resolved_at 자동 갱신")
        time.sleep(0.5)
    finally:
        fake.close(graceful=True)


def scenario_pair(period: float, duration: int) -> None:
    """robot1·robot2 를 동시에 drive 한다. PairLayer / RobotLayer 회귀 검증용."""
    fakes = [FakeRobot("robot1"), FakeRobot("robot2")]
    stop = threading.Event()

    def _sig(*_):
        stop.set()
    signal.signal(signal.SIGINT, _sig)

    threads = [
        threading.Thread(target=_drive_loop, args=(f, stop, period), daemon=True)
        for f in fakes
    ]
    for t in threads:
        t.start()

    print(f"[pair] robot1+robot2 drive 시작. {duration}초 후 자동 종료 또는 Ctrl+C.")
    try:
        stop.wait(duration)
    finally:
        stop.set()
        for t in threads:
            t.join(timeout=2)
        for f in fakes:
            f.close(graceful=True)
        print("[pair] 종료")


def main() -> None:
    p = argparse.ArgumentParser(prog="fake_robot")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_online = sub.add_parser("online", help="ONLINE/LWT 검증")
    p_online.add_argument("--robot", default="robot1")
    p_online.add_argument("--hold", type=int, default=30, help="대기 시간(초)")

    p_drive = sub.add_parser("drive", help="state 토픽 주기 발행 (idle→moving 반복)")
    p_drive.add_argument("--robot", default="robot1")
    p_drive.add_argument("--period", type=float, default=0.1, help="state 발행 주기(초)")

    p_estop = sub.add_parser("estop", help="FATAL errors 발행 → 자동 해결")
    p_estop.add_argument("--robot", default="robot1")
    p_estop.add_argument(
        "--reason", default="apriltag_timeout",
        help=f"emergency_log.reason 값 중 하나. choices={EMERGENCY_REASONS}",
    )
    p_estop.add_argument("--hold", type=int, default=10, help="해결까지 대기 시간(초)")

    p_pair = sub.add_parser("pair", help="robot1+robot2 동시 drive")
    p_pair.add_argument("--period", type=float, default=0.1)
    p_pair.add_argument("--duration", type=int, default=60)

    args = p.parse_args()

    if args.cmd == "online":
        scenario_online(args.robot, args.hold)
    elif args.cmd == "drive":
        scenario_drive(args.robot, args.period)
    elif args.cmd == "estop":
        scenario_estop(args.robot, args.reason, args.hold)
    elif args.cmd == "pair":
        scenario_pair(args.period, args.duration)


if __name__ == "__main__":
    main()
