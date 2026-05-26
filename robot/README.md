# robot

RPi5(Ubuntu 24.04 Server) 측 ROS2 Jazzy 워크스페이스. 각 로봇의 RPi5에 배포된다.

## 패키지 구성 (`src/`)

| 패키지 | 역할 | 근거 ADR |
|---|---|---|
| `apro_interfaces` | `PairTrigger.msg`·`PairEmergencyStop.msg`·`PairStatus.msg` 등 페어/공용 인터페이스 타입 정의 | 0006 |
| `apro_pair_sync` | 페어 상시 채널 `/pair/*` 발행·구독 (하트비트·상태·e-stop·리프팅 동기·Coupled Mode 상태머신 — 리더 로봇) | 0006 |
| `apro_can_bridge` | SocketCAN ↔ ROS2 토픽 브리지. NUCLEO 프레임을 ROS 메시지로 승격 | 0007 |
| `apro_localization` | AprilTag 감지 + 휠 엔코더 단순 오도메트리 + (조건부) `nav2_amcl` 결합. IMU·EKF 미사용 | 0004 |

## 실행 전제

- 두 로봇 모두 **동일 Wi-Fi LAN**, **동일 `ROS_DOMAIN_ID`**, **Fast DDS Discovery Server** 모드 (리더 = 전륜 로봇). RMW는 `rmw_fastrtps_cpp` 고정.
- `nav2_amcl`은 사용하되 Nav2 planner/BT/controller는 쓰지 않음(ADR-0005).
- 경로는 서버가 VDA5050 `order`로 내려준 `nodes`·`edges` DAG를 수신해 실행.

## scripts/

CAN overlay 활성화, 비트율 설정, `ROS_DOMAIN_ID`·`RMW_IMPLEMENTATION`·`ROS_DISCOVERY_SERVER` 환경변수 세팅 등 부팅·런타임 설정 스크립트.
