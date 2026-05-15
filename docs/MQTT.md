# apro MQTT (VDA5050) 토픽

backend ↔ 로봇 간 통신은 VDA5050 v2 규약 위에 구현. 브로커: eclipse-mosquitto 2.

## 브로커 접속

| 환경 | 호스트 | 포트 | 인증 | TLS |
|---|---|---|---|---|
| dev (docker compose) | `mosquitto` (컨테이너) | 1883 | 익명 | X |
| 운영 EC2 | docker network 내부 / 외부 1883 차단 | 1883 | 익명 (현재) | X |

운영 외부 차단 상태 — `AWS SG + docker bridge` 가 외부 1883/8883 접근 거부.
firmware 합의 후 `password_file + ACL + TLS 8883` 활성화 예정 (백로그).
절차: [`infra/mosquitto/config/README.md`](../infra/mosquitto/config/README.md)

## 토픽 형식

```
uagv/v2/apro/{robot_code}/{topic_type}
```

- `robot_code` — 로봇 식별자 (예: `robot1`, `robot2`)
- `topic_type` — `state` | `connection` | `order` | `instantAction`

## 토픽 매트릭스

| topic_type | 방향 | publisher | subscriber | QoS | 용도 |
|---|---|---|---|---|---|
| `state` | 로봇 → 백엔드 | robot1/robot2 | apro-backend | 1 | 로봇 현재 상태·위치 보고 (주기 push) |
| `connection` | 로봇 → 백엔드 (LWT) | robot1/robot2 | apro-backend | 1 | 온라인/오프라인 판정 |
| `order` | 백엔드 → 로봇 | apro-backend | robot1/robot2 | 1 | 이동 / 픽업 / 드롭 명령 |
| `instantAction` | 백엔드 → 로봇 | apro-backend | robot1/robot2 | 1 | E-stop / resume 등 즉시 액션 |

ACL 활성화 시 매트릭스 (현재 templated, `infra/mosquitto/config/acl.example` 참조):

```
apro-backend       readwrite uagv/v2/apro/#
robot1             write  uagv/v2/apro/robot1/{state,connection}
                   read   uagv/v2/apro/robot1/{order,instantAction}
robot2             write  uagv/v2/apro/robot2/{state,connection}
                   read   uagv/v2/apro/robot2/{order,instantAction}
```

## 페이로드 예시

### state (로봇 → 백엔드)

```json
{
  "headerId": 142,
  "timestamp": "2026-05-15T03:12:04.500Z",
  "version": "2.0.0",
  "manufacturer": "apro",
  "serialNumber": "robot1",
  "orderId": "f3a2-...uuid",
  "orderUpdateId": 0,
  "lastNodeId": "12",
  "lastNodeSequenceId": 3,
  "driving": true,
  "agvPosition": {"x": 5.2, "y": 1.3, "theta": 1.57, "mapId": "apro-demo"},
  "actionStates": [],
  "errors": []
}
```

### order (백엔드 → 로봇)

```json
{
  "headerId": 87,
  "timestamp": "2026-05-15T03:12:00.000Z",
  "version": "2.0.0",
  "manufacturer": "apro",
  "serialNumber": "robot1",
  "orderId": "f3a2-...uuid",
  "orderUpdateId": 0,
  "nodes": [
    {"nodeId": "9",  "sequenceId": 0, "released": true, "actions": []},
    {"nodeId": "12", "sequenceId": 2, "released": true, "actions": []},
    {"nodeId": "15", "sequenceId": 4, "released": true,
     "actions": [{"actionId": "lift-1", "actionType": "pick", "blockingType": "HARD", "actionParameters": []}]}
  ],
  "edges": [
    {"edgeId": "9-12", "sequenceId": 1, "startNodeId": "9",  "endNodeId": "12", "released": true},
    {"edgeId": "12-15","sequenceId": 3, "startNodeId": "12", "endNodeId": "15", "released": true}
  ]
}
```

### instantAction (백엔드 → 로봇)

```json
{
  "headerId": 88,
  "timestamp": "2026-05-15T03:12:30.000Z",
  "version": "2.0.0",
  "manufacturer": "apro",
  "serialNumber": "robot1",
  "actions": [
    {"actionId": "estop-1", "actionType": "stopPause", "blockingType": "HARD", "actionParameters": []}
  ]
}
```

샘플 파일: [`infra/mosquitto/samples/`](../infra/mosquitto/samples/) (order / instant_estop / instant_resume).

## 백엔드 처리 흐름

- 구독: `_STATE_TOPIC = "uagv/v2/apro/+/state"`, `_CONNECTION_TOPIC = "uagv/v2/apro/+/connection"`
  ([`backend/apro/main.py`](../backend/apro/main.py))
- 메시지 디스패치: 토픽의 마지막 세그먼트로 `state` / `connection` 핸들러 분기
  ([`backend/apro/mqtt/state_handler.py`](../backend/apro/mqtt/state_handler.py), [`mqtt/connection_handler.py`](../backend/apro/mqtt/connection_handler.py))
- 발행: `mqtt/publisher.py` 의 `publish_instant_action`, dispatcher 의 order 발행
- 재연결: 5초 간격 무한 retry (`_RECONNECT_INTERVAL`)

## MQTT 수동 검증 (dev)

```bash
# 구독
docker exec -it apro-mosquitto mosquitto_sub -h localhost -t "uagv/v2/apro/+/state"

# 발행 (instantAction stopPause)
docker exec -it apro-mosquitto mosquitto_pub -h localhost \
    -t "uagv/v2/apro/robot1/instantAction" \
    -f /mosquitto/samples/instant_estop.json
```

## 시뮬레이션 (fake_robot)

`firmware/` 영역의 `fake_robot.py` 가 로봇 1/2 의 state / connection 을 시뮬레이션.
회귀 검증용. 실 로봇 없이도 입차 → 배정 → 출차 → estop → resume 전체 흐름 가능.
