# ADR-0007: 로봇 내부 RPi5↔NUCLEO 통신은 CAN

**상태**: 채택 (2026-04-20)

## 배경

각 로봇 내부에서 RPi5(ROS2, 고수준)와 NUCLEO-F446RE(실시간 저수준 제어) 사이의 통신 수단이 필요하다. 초기 설계는 UART였으나, 로봇 내부는 모터 드라이버(TB6612FNG)·서보 PWM·메카넘 휠 스위칭 노이즈가 상시 발생하는 환경이고, UART는 노이즈·프레임 오류·안전 메시지 우선순위 처리에 제약이 있다.

교보재에 **RS485 CAN HAT 2개**가 이미 포함되어 있으며 NUCLEO-F446RE는 CAN 컨트롤러를 내장한다. 원래 "캔통신"이라는 구매 사유로 로봇 간 통신을 염두에 두었으나, 로봇 간 통신은 무선으로 가는 것이 확정되어(ADR-0006) 부품이 재배치 가능하다.

## 결정

**각 로봇 내부의 RPi5↔NUCLEO 통신은 CAN 버스를 사용한다.**

- RPi5 측: RS485 CAN HAT + SocketCAN 드라이버
- NUCLEO 측: 내장 CAN 컨트롤러 + STM32 HAL_CAN 드라이버
- 버스 속도: 500 kbps (MVP). 필요 시 1 Mbps로 상향.
- CAN ID 할당 규칙:
  - `0x00X` 영역: 안전·긴급(e-stop, fault, watchdog) — 최고 우선순위
  - `0x1XX` 영역: 모터 제어(목표 속도, PID 파라미터)
  - `0x2XX` 영역: 서보 제어(각도, 리프트 단계)
  - `0x3XX` 영역: 센서 피드백(엔코더, IMU, HC-SR04)
  - `0x4XX` 영역: 텔레메트리·로그

## 결과

- NUCLEO 펌웨어에 `can_proto.c`(프레이밍·콜백 디스패치) 모듈 추가.
- RPi5 측에 ROS2 `apro_uart_bridge` 노드를 `apro_can_bridge`로 대체(UART 관련 명명은 모두 리네이밍).
- CAN HAT 활성화 overlay·비트율 설정 스크립트를 `robot/scripts/setup-can.sh`로 제공.
- CAN ID 할당 규칙과 프레임 페이로드 포맷을 `docs/robot/can-protocol.md`에 별도 문서화.
- 안전 관련 프레임(0x00X)이 항상 우선 처리되므로 위아 보고서의 "on-board 안전 처리" 요구를 구조적으로 만족.

## 고려했던 대안

- **UART 유지**: 구현 단순하나 노이즈 내성·우선순위·안전성에서 열세. 보유 CAN HAT 활용도 무산.
- **USB CDC**: RPi5 USB와 NUCLEO USB 간 가상 시리얼. 커널 지연·재접속 이슈.
- **SPI**: 고속이지만 멀티 마스터·안전 프레임 우선순위 기능 없음.
- **I²C**: 속도·거리 모두 부적합.
