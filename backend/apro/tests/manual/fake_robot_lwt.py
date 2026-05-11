"""LWT 동작 수동 검증용 가짜 로봇.

용도: 이슈 162 투두 6 — 실 브로커에서 LWT 가 발행되는지 확인한다.

사용법:
  1) docker-compose up -d mosquitto postgres redis backend
  2) python tests/manual/fake_robot_lwt.py
  3) 다른 터미널에서 mosquitto_sub -t "uagv/v2/apro/+/connection" -v 로 메시지를 관찰한다.
  4) 스크립트가 sleep 중일 때 Ctrl+C 로 강제 종료한다.
     → 브로커가 keepalive 만료를 감지하면 자동으로 LWT 페이로드를 발행한다.

키 포인트:
  - LWT 는 반드시 connect() '이전' 에 will_set() 으로 등록해야 한다.
  - keepalive 가 짧을수록 LWT 발행이 빨리 일어난다 (테스트용으로 5초).
  - 정상 disconnect 호출 시에는 LWT 가 발행되지 않는다. 반드시 강제 종료해야 한다.
"""
import json
import time

import paho.mqtt.client as mqtt

ROBOT_CODE = "robot1"
TOPIC      = f"uagv/v2/apro/{ROBOT_CODE}/connection"
BROKER     = "localhost"
PORT       = 1883
KEEPALIVE  = 5  # 초. 브로커는 1.5 * keepalive 동안 PING 없으면 끊김으로 간주.

lwt_payload = json.dumps({
    "headerId": 0,
    "timestamp": "2026-05-11T00:00:00Z",
    "serialNumber": ROBOT_CODE,
    # VDA5050 표준상 비정상 종료는 CONNECTIONBROKEN.
    # 핸들러는 connected:false 매핑으로 처리한다.
    "connectionState": "CONNECTIONBROKEN",
})

online_payload = json.dumps({
    "headerId": 1,
    "timestamp": "2026-05-11T00:00:00Z",
    "serialNumber": ROBOT_CODE,
    "connectionState": "ONLINE",
})

client = mqtt.Client(client_id=f"fake-{ROBOT_CODE}")

# ── LWT 등록 — 반드시 connect() 이전에 호출 ───────────────────────────────────
# retain=True 로 두면 새 구독자가 들어올 때 마지막 상태를 즉시 전달받는다.
client.will_set(TOPIC, payload=lwt_payload, qos=1, retain=True)

client.connect(BROKER, PORT, keepalive=KEEPALIVE)

# ── 정상 ONLINE 발행 ─────────────────────────────────────────────────────────
client.publish(TOPIC, online_payload, qos=1, retain=True)
print(f"[fake-robot] ONLINE 발행 완료 — {TOPIC}")

client.loop_start()

print("[fake-robot] 30초 대기. Ctrl+C 로 강제 종료하면 브로커가 LWT 발행.")
try:
    time.sleep(30)
    # 30 초 이후엔 정상 종료 (LWT 미발행). 비교 검증에 활용.
    client.publish(
        TOPIC,
        json.dumps({
            "headerId": 2, "timestamp": "2026-05-11T00:00:00Z",
            "serialNumber": ROBOT_CODE, "connectionState": "OFFLINE",
        }),
        qos=1, retain=True,
    )
    print("[fake-robot] 정상 OFFLINE 발행 후 종료")
    client.loop_stop()
    client.disconnect()
except KeyboardInterrupt:
    # loop_stop / disconnect 를 호출하지 않고 그대로 빠져나간다.
    # → 브로커는 keepalive 만료 후 LWT 를 자동 발행한다 (대략 1.5 * KEEPALIVE 초).
    print("[fake-robot] 강제 종료 — LWT 대기 중...")
