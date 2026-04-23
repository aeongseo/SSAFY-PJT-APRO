# ADR-0006: 쌍 동기화 — Pair Identity / Pair Channel / Pair Coupled Mode 3층 분리

**상태**: 채택 (2026-04-20) · 개정 (2026-04-23, pair mode 정의 및 상·하위 채널 역할 분담 명확화) · 재개정 (2026-04-23, 페어 상시 채널화 및 용어 3분리 — Pair Identity / Pair Channel / Pair Coupled Mode, Fast DDS Discovery Server 채택)

## 배경

페어 리프팅은 두 로봇이 차량이라는 강체로 물리 연결된 상태에서 동기화된 동작("1-2-3 동시 up", 속도·헤딩 맞춤, e-stop 즉시 전파, 하중 기울기 보정)을 요구한다. 위아 기술 조사 보고서는 이 구간의 통신 지연 요구를 **10ms 미만**으로 명시하며, 서버 경유(robot-to-server-to-robot) 왕복으로는 충족이 불가하고 **로봇 간 직접 통신(direct P2P)**이 필수라고 적었다.

한편 작업 할당·경로·상태 보고는 지연 허용도가 높고(10~50ms) 산업 표준과의 호환을 위해 VDA5050 MQTT를 쓰는 것이 바람직하다.

v2 개정에서는 "pair mode"를 **"물리 결합된 순간부터 해제 순간까지"**의 전이 상태로 정의했으나, 운용을 검토한 결과 이 정의가 세 가지 서로 다른 개념(페어의 **정체성**, 페어 **채널**의 가용성, 페어 제어가 **주 경로**가 되는 시점)을 하나로 뭉뚱그리고 있었다. 특히 접근 단계에서도 서버 릴레이 없이 파트너에게 즉시 e-stop을 전파하거나 "나 도착, 너는?"을 교환할 수 있음에도, v2 정의는 이 시점의 로봇↔로봇 통신을 배제하는 방향으로 읽혔다. MVP에서 페어가 영구 1쌍이라는 점도 페어를 미션 단위 임시 관계로 모델링할 필요성을 약화시킨다.

## 결정

**"Pair"를 세 층으로 분리해 정의하고, 아래 두 층은 부팅 시점부터 상시 활성, 최상위만 전이 상태로 관리한다.**

| 층 | 이름 | 수명 | 역할 |
|---|---|---|---|
| 1 | **Pair Identity** | 부팅 시부터 영구 | "어떤 두 로봇이 한 쌍인가" 정적 정의 |
| 2 | **Pair Channel** | 부팅 시부터 상시 가용 | `/pair/*` ROS2 크로스-로봇 토픽 채널 |
| 3 | **Pair Coupled Mode** | 리프팅 시작 ~ 클램프 해제 | 제어 주 경로가 `/pair/*`로 전환된 상태 |

### (1) Pair Identity — 부팅 시점부터 영구

페어는 **부팅 시점부터 확립**되는 영구 관계다. MVP 한정으로 1쌍.

```
pair_A = { front: robot1, rear: robot2 }
```

- **서버 측**: `pairs(pair_id, front_robot_id, rear_robot_id, status)` 테이블. 미션 스케줄러는 **페어 단위**로 큐잉(예: "pair_A 다음 미션 = car_42 입차"). 로봇 개체 스케줄링이 아님.
- **로봇 측**: 각 RPi5의 ROS2 launch 파라미터에 `pair_id` · `role`(front/rear) · `partner_robot_id` 하드코딩.
- **VDA5050 MQTT는 로봇 개체 기준을 유지**(ADR-0008 준수). 서버는 페어 미션 dispatch 시점에 **두 개의 `order` 메시지(각 로봇 주소)로 직렬화**해 발행한다. 두 `order`는 동일 `orderId` 또는 custom `pairMissionId` 확장 필드로 상관되며, 로봇은 수신한 `order`가 자신의 설정된 역할·파트너와 정합하는지 검증한 뒤에만 수락한다.
- 요컨대 **페어 엔티티는 서버 내부·로봇 설정에만 존재**, 외부 프로토콜(MQTT)은 표준 그대로 유지.

### (2) Pair Channel — 부팅 시점부터 상시 가용

두 로봇 RPi5 사이의 ROS2 크로스-로봇 토픽 채널(`/pair/*`)은 **부팅 시점부터 상시 가용**하다. Pair Coupled Mode 진입 여부와 무관하게 살아 있다.

- 매체: 동일 Wi-Fi LAN 위 ROS2 크로스-로봇 토픽(DDS over UDP).
- **Discovery 방식: Fast DDS Discovery Server**. Jazzy 기본 RMW인 Cyclone DDS 대신 Fast DDS(`rmw_fastrtps_cpp`)를 사용한다. 멀티캐스트 기반 자동 discovery는 학내·공용 Wi-Fi AP의 IGMP 스누핑·AP isolation 설정에서 깨지는 사례가 많아 안정성이 낮고, Fast DDS Discovery Server 모드는 **유니캐스트 기반으로 특정 엔드포인트를 참조**해 네트워크 정책 영향을 거의 받지 않는다.
- 구성: 전륜 로봇(리더)이 Discovery Server 역할을 맡고, 후륜 로봇(팔로워)은 리더의 고정 IP:포트를 `ROS_DISCOVERY_SERVER` 환경변수로 참조해 접속. 설정 XML은 `robot/config/dds_discovery_server.xml`로 배포.
- `ROS_DOMAIN_ID`는 두 로봇 동일.
- 토픽 네임스페이스: `/pair/*`
  - `/pair/trigger_lift` — 리프팅 단계 예약 트리거(타임스탬프 포함)
  - `/pair/emergency_stop` — e-stop 브로드캐스트 (Coupled Mode 여부와 무관하게 **상시 유효**)
  - `/pair/status_front`, `/pair/status_rear` — 각자 상태(서보 전류·엔코더·`Lifting` 플래그)
  - `/pair/heartbeat` — 파트너 생존 확인용 주기 메시지 (200ms, 타임아웃 1s)
  - `/pair/coupled_enter`, `/pair/coupled_exit` — Coupled Mode 전이 이벤트(리더 발행)
- QoS:
  - 안전 메시지(`emergency_stop`, `trigger_lift`, `coupled_*`): **Reliable + KeepLast(1)**
  - 고빈도 상태 스트림(`status_*`): **BestEffort + KeepLast(1)**
  - 하트비트: **Reliable + KeepLast(1)**
- 지연 목표: < 20ms.

### (3) Pair Coupled Mode — 전이 상태

페어가 차량을 물리적으로 들고 있는 시간 구간. 이 구간에만 `/pair/*`가 **제어 주 경로**가 된다.

- **진입 트리거 — `Lifting` state**: 각 로봇 NUCLEO가 서보 클램프 암을 작동시켜 타이어를 물고 리프트 완료된 상태를 `Lifting`으로 정의(서보 각도 임계 + 토크/전류 임계 AND로 판정, 세부는 펌웨어 구현 시 확정). 각 로봇은 자신의 `Lifting=true` 전이를 `/pair/status_*`로 즉시 브로드캐스트.
- **진입 판정 — 리더 상태머신**: 리더(전륜) 로봇이 두 `status_*`의 `Lifting` 플래그 AND 조건을 감지하면 `/pair/coupled_enter`를 브로드캐스트. 팔로워는 수신 즉시 로컬 제어 주 경로 플래그를 MQTT `order` 추종 → `/pair/*` 추종으로 전환.
- **해제 트리거**: 목적지 안착 후 클램프 해제·리프트 하강 완료되어 두 로봇 모두 `Lifting=false`가 되면 리더가 `/pair/coupled_exit` 브로드캐스트. 주 경로가 MQTT로 복귀.
- **Coupled Mode 동안**: 리프팅 마이크로 동기·속도/헤딩 미세 조정·이동 중 e-stop은 모두 `/pair/*` 주도. 서버는 상태 모니터링(MQTT `state` 100ms 주기 수신)과 관리자 개입(출구 호출 등)만 수행하며 시간 결정적 제어에 관여하지 않는다.
- **Coupled Mode 밖**: 채널은 여전히 가용하므로 e-stop 조기 전파와 페어 내부 협상("나 도착")에 사용. 단 미션 지시의 **주 경로는 서버 MQTT `order`**이며 `/pair/*`는 **보조 경로**로 동작.

### 상위: 서버 ↔ 로봇 2대

- 매체: 일반 Wi-Fi + MQTT 브로커(Mosquitto 8883, TLS)
- 메시지: VDA5050 코어 토픽 `order` / `state` / `connection` (ADR-0008)
- 용도: 페어 미션 dispatch(두 `order`로 직렬화), 상태 보고(100ms 주기), 원격 명령
- 지연 허용: 10~50ms

### 안전 1차 방어선

위아 보고서 권고에 따라 **장애물·하중 이상의 1차 판단은 통신에 의존하지 않고 각 로봇 NUCLEO 내부(on-board)에서 처리**한다. 페어 e-stop 전파는 2차 보조 경로이며, **Pair Channel 상시 활성 덕분에 Coupled Mode 여부와 무관하게 접근 단계에서도 파트너에게 즉시 전파**된다.

### 파트너 이탈 처리 (MVP 범위)

`/pair/heartbeat` 타임아웃(1s) 발생 시 파트너 이탈로 간주한다.

- 즉시 **페어 전체 정지**(로컬 셀프 트리거 `emergency_stop`).
- 현재 위치·자세 유지. **Coupled Mode 중이면 리프트 하강 금지**(차량 낙하 방지). 클램프·리프트는 마지막 상태 보존.
- MQTT `state`에 `partnerLost` 에러 코드로 서버 보고.
- 복구는 **관리자 개입**으로 수행(자동 리커버리는 MVP 범위 밖 — ADR-0001의 "고가용성·장애 복구 자동화" 제외 항목).
- 리더 승격(팔로워→리더) 로직은 **파트너가 살아 있으나 리더 역할만 실패**한 경우에 한해 적용. 파트너 자체가 오프라인이면 승격해도 페어가 성립하지 않으므로 적용하지 않는다.

## 결과

- **용어 통일**: 이후 모든 문서·코드·로그에서 `Pair Identity`·`Pair Channel`·`Pair Coupled Mode` 세 용어를 구분해 사용. "pair mode"라는 단일 모호 용어는 폐기.
- **서버 DB 스키마**: `pairs(pair_id, front_robot_id, rear_robot_id, status)` 테이블 추가. 미션 테이블은 `pair_id`를 외래키로 참조.
- **서버 dispatch 로직**: 페어 미션 → 두 VDA5050 `order`로 직렬화(동일 `orderId` 공유 또는 custom `pairMissionId` 확장 필드 사용). ADR-0008 코어 준수는 유지.
- **ROS2 msg 타입 정의** (`apro_interfaces`): `PairTrigger.msg`·`PairEmergencyStop.msg`·`PairStatus.msg`(`lifting` 플래그 포함)·`PairHeartbeat.msg`·`PairCoupledEvent.msg`.
- **Fast DDS 전환**: Jazzy 기본 RMW(Cyclone DDS) 대신 Fast DDS 사용. `RMW_IMPLEMENTATION=rmw_fastrtps_cpp` 환경변수 세팅을 로봇 부팅 스크립트에 추가. `ros-jazzy-rmw-fastrtps-cpp` 패키지 설치 필요.
- **Discovery Server 배포**: 리더 IP:포트를 고정하고 `robot/config/dds_discovery_server.xml`과 `ROS_DISCOVERY_SERVER` 환경변수 세팅 스크립트를 `robot/scripts/`에 추가.
- **부팅 시 페어 확립 검증**: 각 로봇 launch에서 파트너의 첫 `/pair/heartbeat` 수신을 확인한 뒤에야 "미션 수신 준비 완료" 상태로 전환. 파트너 미발견 시 MQTT `state`에 `partnerNotFound` 보고.
- **Coupled Mode 상태머신**은 리더 로봇 내부에 구현. 서버는 MQTT `state.operatingMode`(또는 custom 필드)로 상태 이벤트 수신만 하고 개입하지 않음.
- **e-stop 상시 유효**: `/pair/emergency_stop` 구독은 접근 단계부터 항상 활성. 파트너 e-stop 수신 시 즉시 로컬 정지.

## 고려했던 대안

- **유선(CAN/이더넷) 테더**: 두 이동 로봇을 케이블로 묶으면 이동성·시연 품질이 크게 훼손됨.
- **raw UDP 소켓(ROS2 밖)**: 절대 지연은 가장 낮지만 ROS2 통합 공수 중복(같은 정보를 msg와 바이트 포맷으로 이중 표현). MVP에서 이득 부족.
- **MQTT 경유 페어 통신**: 브로커 왕복 지연이 커서 페어 리프팅 요구 불충족.
- **Bluetooth / BLE**: 지연 30~100ms로 부적합.
- **ESP-NOW / NRF24L01 전용 모듈**: 지연 <5ms로 최적이나 추가 HW·펌웨어 필요. MVP 이후 업그레이드 경로로 남김.
- **Cyclone DDS 멀티캐스트 자동 discovery (Jazzy 기본, 이전 ADR-0006 v2 암묵 가정)**: 학내 Wi-Fi의 IGMP 스누핑·AP isolation에 취약. 발견 실패 및 노드 단절 위험. Fast DDS Discovery Server 유니캐스트로 교체.
- **페어를 미션 단위 임시 성립 (이전 ADR-0006 v2)**: 서버가 미션마다 "같이 갈 두 로봇"을 동적으로 페어링. 다중 페어 환경을 가정한 구조지만 MVP는 1쌍 영구이므로 오버스펙. Pair Identity를 부팅 시점부터 영구화해 단순화.
- **페어 전용 MQTT 토픽 추가**: 페어 상관관계를 MQTT 레이어에 표현하기 위해 `uagv/v2/apro/pair/<pairId>/<topic>` 같은 비표준 토픽 도입. VDA5050 스펙 외 토픽이므로 ADR-0008 준수 깨짐. 페어는 **서버 내부 엔티티**로만 두고 MQTT는 로봇 개체 기준 유지하는 방향 채택.
- **파트너 이탈 자동 리커버리**: 대체 로봇 투입·미션 재할당 자동화. MVP 범위(ADR-0001)의 "고가용성·장애 복구 자동화" 제외 원칙과 충돌하므로 관리자 수동 개입으로 한정.
