# ADR-0021: APRO CAN 프로토콜 (RPi5 ↔ STM32)

**상태**: 채택 (2026-05-11) / 개정 (2026-05-12 — 0x110 payload 2byte 확장 + servo ramp 정책)

## 배경

페어 메카넘 AGV의 각 로봇은 RPi5(상위 — ROS2, SLAM, navigation)와 STM32 NUCLEO-F446RE(하위 — 모터 PWM, 엔코더, 서보)로 이원화돼 있다. 두 MCU 사이는 차내 CAN 버스로 연결되며, ROS2 측 `geometry_msgs/Twist`와 STM32 측 4륜 메카넘 제어를 매개할 표준 프로토콜이 필요하다.

본 결정 시점까지 박제된 사항:
- 모터: 엔코더 TT 모터 6V 160RPM, 기어비 120:1 — 4륜 메카넘
- 휠 기하: r = 0.08m, L (휠베이스) = 0.24m, W (트랙) = 0.20m
- 엔코더 1바퀴 카운트: 1987 (실측), rad/count = 2π / 1987 ≈ 0.003163
- 메카넘 역기구학 계수 (L/2 + W/2) = 0.22m
- 이론 최대 v_wheel = 1.34 m/s, ωz_max = 6.09 rad/s
- 운용 상한 (PoC): vx ≤ 0.5 m/s, ωz ≤ 1.5 rad/s

## 결정

### 1. HW 구성

| 항목 | 값 |
|---|---|
| STM32 MCU | NUCLEO-F446RE (bxCAN1 + CAN2 지원) |
| STM32 CAN 핀 | **PB8 = CAN1_RX, PB9 = CAN1_TX (AF9)** |
| STM32 트랜시버 | TJA1050 (보드 내장) |
| RPi5 CAN HAT | Waveshare RS485 CAN HAT 일반판 현재판 (MCP2515) |
| MCP2515 oscillator | **12 MHz** (HAT 상단 발진기 마킹 확인) |
| Bus 물리 | 2-wire CANH/CANL + 공통 GND, 양 끝 120Ω 종단저항 |
| 비트레이트 | **500 kbps** |

PA11/PA12 (bxCAN1 기본 핀)는 다른 용도로 점유돼 있어 PB8/PB9 대체 핀맵을 사용한다.

### 2. bxCAN1 timing (STM32 측)

APB1 클럭 42 MHz 기준:
```c
hcan1.Init.Prescaler = 7;
hcan1.Init.TimeSeg1  = CAN_BS1_8TQ;
hcan1.Init.TimeSeg2  = CAN_BS2_3TQ;
hcan1.Init.SyncJumpWidth = CAN_SJW_1TQ;
// 42M / (7 × (1+8+3)) = 500 kbps
// Sample point = (1+8) / 12 = 75%
```

### 3. CAN ID 표 (낮은 ID = 높은 우선순위)

| 방향 | ID | Name | DLC | 주기 / 트리거 |
|---|---|---|---|---|
| RPi → STM | `0x100` | CMD_VELOCITY | 8 | **50 Hz 주기** (timeout 시 zero 송신) |
| RPi → STM | `0x110` | CMD_LIFT | 2 (DLC=1 호환) | 이벤트 |
| RPi → STM | `0x120` | CMD_EMERGENCY | 1 | 이벤트 |
| STM → RPi | `0x200` | FB_WHEEL_OMEGA | 8 | **50 Hz 주기** |
| STM → RPi | `0x210` | FB_STATUS | 8 | **1 Hz 주기** |

모든 ID는 표준 (11-bit), 모든 payload는 **little-endian**.

### 4. Payload 명세

#### `0x100` CMD_VELOCITY (8B)
```
offset  type    field        scale / 단위
[0:2]   int16   vx_mm_s      m/s × 1000  (예: 0.2 m/s → 200)
[2:4]   int16   vy_mm_s      m/s × 1000
[4:6]   int16   wz_mrad_s    rad/s × 1000 (예: 1.5 rad/s → 1500)
[6]     uint8   flags        bit0 = fresh (1 = 새 명령, 0 = zero/timeout)
[7]     uint8   counter      0~255 wrap (디버그/drop 감지용, STM32는 무시)
```

#### `0x110` CMD_LIFT (2B, DLC=1 호환)
```
offset  type    field           의미
[0]     uint8   servo1_target   0 = lower (0°), nonzero = lift (90°)   ← 전륜 픽업 서보
[1]     uint8   servo2_target   0 = lower (0°), nonzero = lift (90°)   ← 후륜 픽업 서보
```
차량 픽업은 전/후륜 서보 두 개로 동시에 들어올리는 구조다. PoC 단계의 운용 정책은 **단순 동시(옵션 i)** — RPi5 측 `/lift_cmd` (Bool) 수신 시 `bytes([val, val])` 2byte payload로 송신해 두 서보에 같은 target을 명령한다.

**DLC=1 backward-compat**: STM32가 DLC=1로 수신한 경우 `servo1_target`만 들어온 것으로 보고 `servo2_target := servo1_target`로 복제한다. 펌웨어/브릿지 비대칭 배포 단계에서 안전 동작을 보장.

#### `0x120` CMD_EMERGENCY (1B)
```
[0]  uint8: 1 = e-stop 활성, 0 = e-stop 해제
```
e-stop 활성 중에는 STM32가 `0x100`을 **무시**한다. 해제는 명시적 `0x120#00` 송신 필요.

#### `0x200` FB_WHEEL_OMEGA (8B)
```
offset  type    field    scale
[0:2]   int16   w_fl     rad/s × 100  (예: 1.23 rad/s → 123)
[2:4]   int16   w_fr     rad/s × 100
[4:6]   int16   w_rl     rad/s × 100
[6:8]   int16   w_rr     rad/s × 100
```
순서: **FL → FR → RL → RR** 고정. 한 바퀴의 회전 방향 부호는 실 통합 시 캘리브레이션으로 확정한다.

#### `0x210` FB_STATUS (8B)
```
offset  type    field
[0]     uint8   state         1 = running, 2 = e-stop active
[1]     uint8   err_code      현재 0 (확장 예약)
[2]     uint8   lift_state    현재 0 (확장 예약)
[3]     uint8   batt_pct      현재 0 (확장 예약)
[4:6]   uint16  fault_bits    bit0 = e-stop, 그 외 0 (확장 예약), little-endian
[6]     uint8   counter       0~255 wrap
[7]     uint8   reserved      0
```

### 5. 운영 정책

| 정책 | 내용 |
|---|---|
| **cmd_vel timeout** | STM32 측 200 ms — 마지막 `0x100` 수신 후 200 ms 무수신 시 `mecanum_stop()` |
| **timeout 복귀** | 별도 해제 명령 불필요. 새 `0x100` 도착 시 즉시 재개 |
| **e-stop 중 명령** | STM32가 `0x100`을 무시. `0x110`/`0x120`은 수용 |
| **e-stop 해제** | 명시적 `0x120#00` 송신 (자동 해제 없음) |
| **flags / counter (`0x100`)** | STM32 무시. RPi5 측에서 디버그용 사용 |
| **counter (`0x210`)** | STM32가 증가시켜 송신. RPi5 측이 drop 감지에 사용 |
| **joystick vs CAN 우선순위** | STM32 내부 `can_is_control_active()`가 1이면 main loop의 joystick 제어를 막음. CAN 명령이 활성이면 CAN 우선 |
| **lift servo ramp** | `0x110` 수신 시 즉시 PWM jump 금지. STM32가 5 ms 주기 main loop tick마다 현재 각도 → target 각도로 **1°/tick** 점진 적용 (0→90° = 약 450 ms). 빠른 PWM 변경 시 서보 진동/오버슛이 발생해 차량 픽업 시 위치가 틀어지는 문제 방지 |
| **lift 양 서보 동시성** | 옵션 (i) 단순 동시 — 두 서보 PWM 채널은 같은 target에 대해 독립 ramp. PoC 단계에서 두 서보의 기계적 부하 비대칭으로 인한 미세 timing 차는 허용. 후속 단계에서 검토 |

### 6. ROS2 측 인터페이스

`apro_can_bridge` 패키지 내 2개 노드.

#### `can_bridge_node`
구독:
- `/cmd_vel` (`geometry_msgs/Twist`) — 50 Hz로 `0x100` 변환 송신
- `/lift_cmd` (`std_msgs/Bool`) — 이벤트 `0x110` 송신
- `/estop_cmd` (`std_msgs/Bool`) — 이벤트 `0x120` 송신

발행:
- `/wheel_omega` (`std_msgs/Float32MultiArray`, len=4) — `0x200` → rad/s (펌웨어 ×100 scale 해제)
- `/robot_status` (`std_msgs/UInt8MultiArray`) — `0x210` 일부 + e-stop transition 시 ROS 로그

#### `wheel_odom_node`
구독:
- `/wheel_omega`

발행:
- `/odom` (`nav_msgs/Odometry`)
- `odom → base_link` TF

메카넘 forward kinematics:
```python
vx  = (w_fl + w_fr + w_rl + w_rr) * r / 4
vy  = (-w_fl + w_fr + w_rl - w_rr) * r / 4
wz  = (-w_fl + w_fr - w_rl + w_rr) * r / (4 * (L/2 + W/2))
```
부호 컨벤션은 펌웨어 측 메카넘 매트릭스와 실측 캘리브레이션 결과로 확정한다.

## 결과

### 신규 자산
- `apro_can_bridge` 패키지 (ROS2 Jazzy + python-can)
- `docs/setup_rpi5_can.md` (HW 설정 + dtoverlay)
- STM32 측 `can.c` / `mecanum.c` / `encoder.c` (팀원 작업, 본 ADR과 일치)

### 호환 / 확장 여지
- ADR-0014 ~ 0019 (페어 navigation)와는 토픽 레벨에서 결합 — 본 ADR은 단일 robot의 RPi5↔STM32 통신에 한정
- Cartographer `use_odometry = true` 활성화 시 `/odom`을 prior로 사용 (ADR-0020 후속 예정)
- Phase 2 lift 액션 — `/lift_cmd` Bool은 현재 두 서보를 동시 제어하는 단순 토글. 전/후륜 개별 제어가 필요해지면 `Bool` → enum 또는 `UInt8MultiArray(len=2)` 메시지로 확장 검토 (0x110 payload는 이미 2byte라 protocol 변경 불요)
- `0x210` 확장 필드 (`err_code`, `lift_state`, `batt_pct`, `fault_bits`) 정의는 펌웨어 측과 별도 박제 필요

## 박제 우려사항

- **휠 회전 방향 부호** — 메카넘 forward/inverse kinematics 부호는 모터 배선/방향 컨벤션에 의존. 실 통합 시 한 바퀴씩 양 ω 입력으로 검증 후 부호 보정 필요. ROS2 측 변환 식은 표준 컨벤션 가정.
- **HAT oscillator 검증** — 12 MHz 가정이 실물 마킹과 일치하지 않으면 같은 500 kbps 설정이라도 bit timing 어긋나 `bus-off` 발생. 첫 실 통합 시 candump으로 확인.
- **e-stop UI 부재** — HW e-stop 버튼 없음. SW e-stop만 의존. 비상 시 RPi5/네트워크 장애로 `0x120` 전송 자체가 막힐 가능성. 추후 HW e-stop 추가 검토.
- **open-loop 속도 제어** — STM32 측이 PWM 직접 출력 (현재). cmd_vel 100 mm/s 명령이 실 속도와 직접 비례하지 않을 수 있다. 매핑 후 odom 누적 오차 누적 시 closed-loop PID 도입 (CAN 프로토콜 변경 없이 펌웨어 내부에서 분기).
- **multi-pair 환경** — 본 ADR은 단일 robot 내 CAN. 페어 두 대가 같은 CAN bus를 공유한다면 ID 충돌 — 현재 가정은 각 robot이 별도 CAN 도메인 (RPi5 ↔ STM32 1:1).
- **lift servo ramp 책임** — ramp는 **STM32 측에서만** 수행. RPi5 / `apro_can_bridge`는 target만 송신하고 ramp 진행 도중에 같은 target 재송신해도 부작용 없도록 펌웨어 측에서 idempotent 처리 필요. 만약 RPi5가 ramp까지 책임지면 CAN 부하 + jitter로 진동 재발 가능.

## 후속 작업

- (확정) `apro_can_bridge` 패키지 구현 + vcan0 단위 테스트 (본 ADR과 함께 진행)
- (확정) `docs/setup_rpi5_can.md` 박제 (팀원 가이드 기반)
- (확정) STM32 측 lift ramp 로직 구현 + servo2 PWM 채널 매핑 (본 개정과 짝)
- (선택) STM32 측 `0x210` 확장 필드 정의 — 펌웨어 진척에 따라
- (선택) ADR-0022 박제 — `/odom` ↔ Cartographer `use_odometry` 통합 결정 및 캘리브레이션 절차
- (선택) 휠 부호 캘리브레이션 절차 박제 — 실 통합 후 결과 반영
