# 수동 검증 스크립트

실로봇 없이 EP-70/71/72 의 BE → DB → WS → FE 파이프라인을 단독으로 검증/시연하기 위한 도구 모음.

## 사전 조건

```bash
# 인프라 기동
docker-compose up -d mosquitto postgres redis backend

# 시드 데이터 적재 (robot1·robot2 페어, 슬롯, apriltag 등)
cd backend/apro && python seed.py
```

## fake_robot_lwt.py

MQTT LWT(Last Will and Testament) 가 브로커에서 정상 발행되는지만 확인하는 최소 검증 스크립트.

```bash
python tests/manual/fake_robot_lwt.py
# 다른 터미널에서
mosquitto_sub -t "uagv/v2/apro/+/connection" -v
# Ctrl+C 강제 종료 → 약 1.5*keepalive 초 후 CONNECTIONBROKEN 발행 확인
```

## fake_robot.py

VDA5050 state / connection 토픽을 시나리오별로 발행하는 종합 시뮬레이터. EP-71 상태 로깅, EP-70 위치 추적, 긴급 로그 자동 해결까지 한 스크립트로 검증한다.

### 시나리오

| 서브커맨드 | 검증 대상 |
|---|---|
| `online` | connection 토픽 ONLINE / LWT 흐름. backend `handle_connection_message` 와 robot.status 동기화 |
| `drive`  | state 토픽 주기 발행 → `robot_location_log` INSERT + WS `/ws/robots/{id}/location` 푸시 + `robot_status_log` 적재 |
| `estop`  | FATAL `errors[]` → `emergency_log` INSERT + 어드민 모달 알림 + errors=[] 발행 시 자동 해결 |
| `pair`   | robot1·robot2 동시 drive → 어드민 PairLayer / RobotLayer 회귀 |

### 사용 예

```bash
# 1) ONLINE/LWT
python tests/manual/fake_robot.py online --robot robot1 --hold 30

# 2) 위치/상태 주기 발행 (기본 100ms)
python tests/manual/fake_robot.py drive --robot robot1
python tests/manual/fake_robot.py drive --robot robot1 --period 0.2

# 3) 긴급 로그 시나리오 — 10초 후 자동 해결
python tests/manual/fake_robot.py estop --robot robot1 --reason apriltag_timeout --hold 10
# manual_stop 은 자동 해결되지 않으므로 어드민에서 /resume 호출로 해제
python tests/manual/fake_robot.py estop --robot robot1 --reason manual_stop

# 4) 페어 동시 운행
python tests/manual/fake_robot.py pair --duration 120
```

### 시연 추천 루틴

1. `drive --robot robot1` 1분 → 어드민 맵에서 마커 회전 + 상태 카드 idle↔moving 토글 확인
2. `estop --reason apriltag_timeout` → 어드민 긴급 로그 페이지 알림 → 10초 뒤 resolved_at 자동 채워짐 확인
3. `pair` → 두 로봇이 따로 그려지는지 + PairLayer 가 페어 라인 그리는지 확인
4. 마지막에 `online --hold 5` 후 Ctrl+C → connection 핸들러가 robot.status=offline 으로 내리는지 확인

### 페이로드 호환성

state 페이로드 필드는 `mqtt/state_handler.py` 가 기대하는 VDA5050 확장 형식과 1:1 매칭된다.

- `robotStatus` ∈ `_VALID_ROBOT_STATUSES`
- `errors[].errorType` ∈ `_VALID_EMERGENCY_REASONS`
- `errors[].errorLevel == "FATAL"` 만 emergency_log 에 INSERT 된다 (WARNING 은 무시)
- `errors == []` 발행 시 미해결 로그가 자동 마감되나 `manual_stop` 은 제외

이 enum 들을 수정하면 state_handler 의 화이트리스트도 동기 수정해야 한다.

### 한계

- 실제 태스크 ACK(`lastAck.ackType = received/done`) 시나리오는 포함하지 않는다.
  태스크 발행은 BE 가 자동으로 하는데, fake_robot 이 task_id 를 알 방법이 없어
  현재는 입출차 요청 → BE Order 발행 → fake_robot 이 ACK 흉내내는 흐름이 미구현.
  필요 시 `--task-id` 인자를 받아 received/done 을 순차 발행하는 서브커맨드를 추가.
- `nodeStates` / `edgeStates` 는 빈 배열만 보낸다. graph reservation 검증이 필요하면 별도 확장.
