# RPi5 CAN Setup Guide

APRO RPi5와 NUCLEO-F446RE 사이의 내부 CAN 통신 설정 가이드입니다.

## Hardware

현재 사용하는 HAT는 일반형 Waveshare RS485 CAN HAT 현재판으로 보고 설정합니다.

| 항목 | 값 |
|---|---|
| CAN HAT | Waveshare RS485 CAN HAT, 일반형 현재판 |
| CAN controller | MCP2515 |
| MCP2515 oscillator | 12 MHz |
| CAN bitrate | 500 kbps |
| Linux interface | `can0` |
| SPI interrupt GPIO | GPIO25 |

오실레이터는 HAT 위 은색 금속 부품에 적힌 숫자입니다.
`12.000` 또는 `12000`이면 12 MHz입니다.

## Wiring

RPi5 CAN HAT와 STM32 CAN transceiver는 CANH/CANL 두 선으로 연결합니다.

| RPi5 HAT | STM32 side |
|---|---|
| CANH | CANH |
| CANL | CANL |
| GND | GND |

버스 양 끝에는 120 ohm 종단저항이 필요합니다. 단일 구간이면 양 끝 2개만 둡니다.

## Enable MCP2515 Overlay

RPi OS Bookworm 계열에서는 보통 아래 파일을 수정합니다.

```bash
sudo nano /boot/firmware/config.txt
```

아래 내용을 추가합니다.

```ini
dtparam=spi=on
dtoverlay=mcp2515-can0,oscillator=12000000,interrupt=25
```

저장 후 재부팅합니다.

```bash
sudo reboot
```

## Bring Up can0

재부팅 후 `can0`가 보이는지 확인합니다.

```bash
ip link show can0
```

`can0`를 500 kbps로 올립니다.

```bash
sudo ip link set can0 down
sudo ip link set can0 type can bitrate 500000 restart-ms 100
sudo ip link set can0 up
```

상태 확인:

```bash
ip -details link show can0
```

정상이라면 `bitrate 500000`과 `state ERROR-ACTIVE`가 보여야 합니다.

## Optional: Install CAN Tools

`candump`, `cansend`가 없으면 설치합니다.

```bash
sudo apt update
sudo apt install -y can-utils
```

## Smoke Test

STM32 펌웨어가 올라가 있고 CANH/CANL이 연결된 상태에서 RPi5에서 수신을 봅니다.

```bash
candump can0
```

STM32는 현재 펌웨어 기준으로 아래 프레임을 주기 송신합니다.

| ID | 주기 | 의미 |
|---|---:|---|
| `0x200` | 50 Hz | 4륜 각속도, `int16 * 4`, rad/s x 100 |
| `0x210` | 1 Hz | 상태 프레임 |

RPi5에서 속도 명령을 보낼 때는 `0x100`을 사용합니다.
payload는 little-endian입니다.

```text
0x100:
int16 vx_mm_s
int16 vy_mm_s
int16 wz_mrad_s
uint8 flags
uint8 counter
```

예: 전진 `vx = 100 mm/s`, `vy = 0`, `wz = 0`, flags `0`, counter `1`

```bash
cansend can0 100#6400000000000001
```

정지 명령:

```bash
cansend can0 100#0000000000000002
```

소프트 e-stop:

```bash
cansend can0 120#01
```

e-stop 해제:

```bash
cansend can0 120#00
```

리프트 명령은 Phase 2용입니다. 현재 STM32 펌웨어에서는 서보 1번에 임시 매핑되어 있습니다.

```bash
cansend can0 110#01
cansend can0 110#00
```

## Troubleshooting

### can0가 안 보임

`/boot/firmware/config.txt`에 아래 두 줄이 있는지 확인합니다.

```ini
dtparam=spi=on
dtoverlay=mcp2515-can0,oscillator=12000000,interrupt=25
```

SPI가 잡혔는지도 확인합니다.

```bash
ls /dev/spidev*
dmesg | grep -i mcp
```

### candump에 아무것도 안 보임

다음을 순서대로 확인합니다.

1. CANH와 CANL이 서로 뒤집히지 않았는지 확인합니다.
2. GND가 연결되어 있는지 확인합니다.
3. 양 끝 120 ohm 종단저항이 있는지 확인합니다.
4. STM32가 500 kbps로 설정되어 있는지 확인합니다.
5. HAT 오실레이터가 정말 12 MHz인지 실물 마킹을 확인합니다.

### error frame 또는 bus-off 발생

오실레이터 설정이 틀리면 같은 `500 kbps`를 설정해도 실제 CAN bit timing이 어긋납니다.
우리 HAT는 현재판 일반형 기준 12 MHz이므로 아래 값을 사용합니다.

```ini
dtoverlay=mcp2515-can0,oscillator=12000000,interrupt=25
```

만약 실물 발진기 마킹이 다르면 이 값도 같이 바꿔야 합니다.

| 마킹 | 설정값 |
|---|---|
| `8.000` | `oscillator=8000000` |
| `12.000` | `oscillator=12000000` |
| `16.000` | `oscillator=16000000` |

## Current STM32 Match Point

STM32 쪽 CAN timing은 아래 값으로 맞춥니다.

```c
hcan1.Init.Prescaler = 7;
hcan1.Init.TimeSeg1 = CAN_BS1_8TQ;
hcan1.Init.TimeSeg2 = CAN_BS2_3TQ;
hcan1.Init.SyncJumpWidth = CAN_SJW_1TQ;
```

계산:

```text
42 MHz / (7 * (1 + 8 + 3)) = 500 kbps
sample point = (1 + 8) / 12 = 75%
```
