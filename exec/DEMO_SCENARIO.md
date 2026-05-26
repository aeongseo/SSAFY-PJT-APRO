# 시연 시나리오 — S14P31A109 스마트 주차 플랫폼 (APRO)

## 0. 시연 전 준비 (사전 점검)

| 항목 | 점검 명령 / 확인 |
|---|---|
| EC2 컨테이너 healthy | `docker compose ps` — postgres / backend / frontend / nginx 모두 healthy |
| HTTPS 도달 | `curl -I https://k14a109.p.ssafy.io` → 200 OK |
| 로봇 부팅 (leader pi.local, follower pi2.local) | `ssh pi.local "systemctl status apro-robot"` → active running |
| ROS_DOMAIN_ID 일치 | 두 RPi 모두 `echo $ROS_DOMAIN_ID` = 42 |
| 로봇 connection 상태 | 어드민 대시보드 robot1/robot2 = ONLINE |
| MQTT 브로커 도달 | `mosquitto_sub -h k14a109.p.ssafy.io -p 1883 -t 'uagv/v2/apro/+/state' -v` |
| LiDAR 정상 | RViz 에서 `/scan` 토픽 확인 (선택) |
| 초기 DB 시드 | `exec/initial_dump.sql` 적용 완료 (주차장 그래프 + 슬롯 등록 상태) |

## 1. 시연 흐름 개요

```
[1] 입차 페이지에서 입차 요청
        ↓
[2] 출차 페이지에서 출차 요청
        ↓
[3] 관제 슬롯 맵 페이지에서 차량 입차 확인
        ↓
[4] 관제 슬롯 맵 페이지에서 입차 후 바로 출차 업무 진행 확인
```

## 2. 시연 단계별 상세

### 단계 1 — 입차 페이지에서 입차 요청

| 항목 | 내용 |
|---|---|
| 페이지 | 입차 키오스크 페이지 |
| 동작 | 차량 번호 입력 → 입차 요청 버튼 클릭 |
| 결과 | BE 가 가용 슬롯 자동 할당 + VDA5050 order 발행 → 로봇 페어 출동 |

![입차 요청](./result_images/입차요청.png)

### 단계 2 — 출차 페이지에서 출차 요청

| 항목 | 내용 |
|---|---|
| 페이지 | 출차 키오스크 페이지 |
| 동작 | 차량 번호 입력 → 출차 요청 버튼 클릭 |
| 결과 | BE 가 해당 차량이 점유 중인 슬롯 조회 + 역방향 order 발행 → 로봇 페어 슬롯으로 이동 |

### 단계 3 — 관제 슬롯 맵 페이지에서 차량 입차 확인

| 항목 | 내용 |
|---|---|
| 페이지 | 관제 슬롯 맵 페이지 (어드민) |
| 확인 사항 | 단계 1 의 입차 요청에 따라 할당된 슬롯이 OCCUPIED 표시로 갱신, 차량 번호 라벨 표시 |
| 검증 포인트 | 평면도에서 슬롯 색상 / 차량 마커 / 로봇 페어 위치가 실시간 (WebSocket) 동기화 |

![관제 슬롯 맵 페이지 — 입차 확인](./result_images/관제슬롯_맵페이지.png)

### 단계 4 — 관제 슬롯 맵 페이지에서 입차 후 바로 출차 업무 진행 확인

| 항목 | 내용 |
|---|---|
| 페이지 | 관제 슬롯 맵 페이지 + 태스크 모니터링 |
| 확인 사항 | 단계 2 의 출차 요청이 즉시 task 로 등록 / 진행 중 표시, 로봇 페어가 해당 슬롯으로 이동하는 모습이 평면도에서 실시간 추적됨 |
| 검증 포인트 | task 큐가 입차 → 출차 순으로 직렬 처리, robot1 / robot2 상태가 RECEIVED → IN_PROGRESS → DONE 으로 정상 전환 |

![관제 슬롯 맵 페이지 — 태스크 모니터링](./result_images/관제슬롯_맵페이지_태스크모니터링.png)

## 2.1 관제 페이지 부가 모니터링 (시연 중 보조 화면)

시연 중 또는 사전 점검 시 참고할 수 있는 관제 페이지의 추가 화면.

### 관제 페이지 접속

![관제 페이지 접속](./result_images/관제페이지접속.png)

### 로봇 상태 확인

robot1 / robot2 의 ONLINE/OFFLINE, 배터리, 현재 task, 마지막 state 시각 등을 점검.

![로봇 상태 확인](./result_images/로봇상태확인.png)

### 긴급 로그 확인

E-stop 발동, 에러 코드, 통신 끊김 등 긴급 이벤트 로그 확인.

![긴급 로그 확인](./result_images/긴급로그확인.png)

## 3. 트러블슈팅 (시연 중 발생 가능)

| 증상 | 즉시 대응 |
|---|---|
| 로봇이 움직이지 않음 | `journalctl -u apro-robot -n 50 -f` 로 로그 확인, ROS_DOMAIN_ID 일치 점검 |
| follower 만 멈춤 | follower RPi 의 `/etc/apro_role` = `follower` 확인 |
| BE state 가 안 들어옴 | mosquitto_sub 로 직접 확인, robot2 만 안 들어오면 .bashrc ROS_DOMAIN_ID 점검 |
| MQTT 연결 실패 | broker 컨테이너 healthy 확인, 1883 포트 UFW 허용 |
| 어드민 로그인 실패 | `.env` 의 ADMIN_PASSWORD / ADMIN_PASSWORD_HASH 확인 (운영은 해시 필수) |
| 평면도 갱신 안됨 | WebSocket `/ws` 연결 상태 (브라우저 콘솔), JWT 만료 시 재로그인 |
| 페어 yaw 틀어짐 | 두 로봇 사이 거리 측정, fix/297 의 D 옵션 적용 여부 |

## 4. 시연 종료 후

- 어드민 대시보드에서 주차/출차 기록 정상 표시 캡처
- 로봇 페어 standby 복귀 + ONLINE 유지 확인
- 시뮬레이션 백업 (`simulation/SETUP.md`) — 실 로봇 장애 시 Gazebo 시뮬로 대체 시연

---

> **시연 시 사용 자격 증명 / URL** 은 시연 직전에 별도 시연자 노트로 전달 (본 문서는 일반 가이드).
