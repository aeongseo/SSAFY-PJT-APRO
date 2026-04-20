# firmware

NUCLEO-F446RE 저수준 실시간 제어 펌웨어 (STM32CubeIDE + FreeRTOS).

## 담당 영역

- 4륜 모터 PID 제어 (TB6612FNG 구동)
- 서보 PWM 제어 (MG958 ×2, 클램프 암 구동)
- 센서 샘플링 (엔코더, IMU, HC-SR04)
- CAN 프로토콜 처리 (`can_proto.c`, ID 체계 ADR-0007)
- On-board 안전 판단 (장애물·하중 이상 1차 방어선, ADR-0006)

## CAN ID 영역 (ADR-0007)

| ID | 용도 | 우선순위 |
|---|---|---|
| `0x00X` | 안전·긴급 (e-stop, fault, watchdog) | 최고 |
| `0x1XX` | 모터 제어 (목표 속도, PID 파라미터) | |
| `0x2XX` | 서보 제어 (각도, 리프트 단계) | |
| `0x3XX` | 센서 피드백 (엔코더, IMU, HC-SR04) | |
| `0x4XX` | 텔레메트리·로그 | 최저 |

버스 속도는 MVP 기준 500 kbps.
