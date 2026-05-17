# Gazebo 시뮬레이션 환경 (실로봇 백업)

시연 D-day 실물 로봇이 작동하지 않을 경우를 대비한 Gazebo Harmonic 기반 시뮬레이션 환경.

## 목적

- 실물 로봇과 동일한 VDA5050/MQTT 인터페이스로 BE/FE 시연 가능
- 페어 로봇(leader/follower) 운반 동작 시각화 (현대위아 방식 — 타이어 그리퍼)
- 다중 페어 동시 task 처리 시연 (경로 산정 알고리즘 N대 검증)

## 디렉토리 구조

```
simulation/
├── README.md           # 이 파일
├── SETUP.md            # 시연 PC 환경 셋업 가이드 (월요일 이전용)
├── .gitignore
└── ws/                 # ROS2 워크스페이스 (colcon)
    └── src/
        └── apro_sim/   # 시뮬레이션 패키지
            ├── package.xml
            ├── setup.py
            ├── apro_sim/
            ├── urdf/       # (Task 2)
            ├── worlds/     # (Task 3)
            └── launch/     # (Task 5)
```

## 빠른 시작 (환경 셋업이 끝났다고 가정)

```bash
cd simulation/ws
colcon build --symlink-install
source install/setup.bash

# (Task 6에서 채워질 시작 스크립트)
# bash ../scripts/start_demo.sh
```

## 환경 셋업이 처음이면

**[SETUP.md](./SETUP.md)** 를 참고하세요. WSL2 + ROS2 Jazzy + Gazebo Harmonic 설치 절차가
실제 검증된 명령어 순서대로 정리돼 있습니다.

## 실로봇과의 차이

| 항목 | 실로봇 | 시뮬 |
|---|---|---|
| 측위 | AprilTag + 천장 카메라 | Gazebo ground-truth pose |
| 동력 | STM32 + CAN | Gazebo mecanum drive plugin |
| 통신 | MQTT (실물 동일) | MQTT (실물 동일) |
| 차량 결합 | 타이어 그리퍼로 물리 결합 | DetachableJoint 동적 결합 |

시뮬에서 *비활성화* 되는 패키지:
- `apro_localization` (AprilTag 측위 — ground truth로 대체)
- `apro_can_bridge` (CAN — Gazebo plugin이 직접 ROS topic 발행)

시뮬에서 *그대로* 사용하는 패키지:
- `apro_waypoint_follower` (leader pure pursuit + follower P feedback)
- `apro_mqtt_bridge` (VDA5050 ↔ MQTT)
- `apro_interfaces` (메시지 정의)

## 관련 티켓

S14P31A109-298 [SM] Gazebo 기반 페어 로봇 시뮬레이션 환경 구축
