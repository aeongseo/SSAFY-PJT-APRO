# robot

RPi5(Ubuntu 24.04 Server) 측 ROS2 Jazzy 워크스페이스. 각 로봇의 RPi5에 배포된다.

## 패키지 구성 (`src/`)

| 패키지 | 역할 | 근거 ADR |
|---|---|---|
| `apro_interfaces` | `PairTrigger.msg`·`PairEmergencyStop.msg`·`PairStatus.msg` 등 페어/공용 인터페이스 타입 정의 | 0006 |
| `apro_pair_sync` | 페어 내부 ROS2 크로스-로봇 토픽(`/pair/*`) 발행·구독. 리프팅 동기·e-stop 전파·속도 미세 조정 | 0006 |
| `apro_can_bridge` | SocketCAN ↔ ROS2 토픽 브리지. NUCLEO 프레임을 ROS 메시지로 승격 | 0007 |
| `apro_localization` | AprilTag 감지 + `nav2_amcl` 결과 + EKF(`robot_localization`) 오도메트리 결합 | 0004 |

## 실행 전제

- 두 로봇 모두 **동일 Wi-Fi LAN**, **동일 `ROS_DOMAIN_ID`**.
- `nav2_amcl`은 사용하되 Nav2 planner/BT/controller는 쓰지 않음(ADR-0005).
- 경로는 서버가 VDA5050 `order`로 내려준 `nodes`·`edges` DAG를 수신해 실행.

## scripts/

CAN overlay 활성화, 비트율 설정, ROS_DOMAIN_ID 내보내기 등 부팅·런타임 설정 스크립트.
