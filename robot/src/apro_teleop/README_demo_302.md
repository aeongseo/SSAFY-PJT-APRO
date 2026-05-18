# S14P31A109-302 시연 셋업 가이드 (LiDAR-less)

이 노드는 LiDAR/AMCL 없이 **wheel_odom 기반 open-loop** 로 페어 로봇을
키보드 + 자동 시퀀스로 시연한다. 운영 launch (mapping/localization) 와
경로 추종(`apro_waypoint_follower`) 흐름을 우회하므로 **develop 머지 금지**.

브랜치: `feat/ROBOT-S14P31A109-64-경로이동`
관련 태스크: `S14P31A109-302`

---

## 1. 양쪽 RPi5 셋업 (leader / follower)

각 RPi5 에 같은 브랜치를 체크아웃 + 빌드.

```bash
# leader RPi5 / follower RPi5 양쪽 동일
cd ~/S14P31A109
git fetch origin
git checkout feat/ROBOT-S14P31A109-64-경로이동
colcon build --packages-select apro_can_bridge apro_teleop --symlink-install
source install/setup.bash
```

`can0` 인터페이스 활성화 (별도 시연 절차에 따름).

### can_bridge_node 를 네임스페이스 분리해서 실행

**leader RPi5**:
```bash
ros2 run apro_can_bridge can_bridge_node \
    --ros-args -r __ns:=/leader \
    --params-file ~/S14P31A109/install/apro_can_bridge/share/apro_can_bridge/config/can_params.yaml
```

**follower RPi5**:
```bash
ros2 run apro_can_bridge can_bridge_node \
    --ros-args -r __ns:=/follower \
    --params-file ~/S14P31A109/install/apro_can_bridge/share/apro_can_bridge/config/can_params.yaml
```

### wheel_odom_node 도 같이 (양쪽)

**leader RPi5**:
```bash
ros2 run apro_can_bridge wheel_odom_node \
    --ros-args -r __ns:=/leader -p publish_tf:=false \
    --params-file ~/S14P31A109/install/apro_can_bridge/share/apro_can_bridge/config/can_params.yaml
```

**follower RPi5**: leader_ns 만 `/follower` 로 교체.

→ `/leader/cmd_vel`, `/leader/lift_cmd`, `/leader/wheel_omega`, `/leader/odom`,
  `/follower/...` 가 자동 매핑된다. 코드 수정 0.

---

## 2. 키보드 노드 실행 (leader RPi5 SSH 세션)

```bash
# PC 에서 leader RPi5 로 SSH 접속 후
cd ~/S14P31A109
source install/setup.bash
ros2 run apro_teleop keyboard_pair_demo_node \
    --ros-args --params-file install/apro_teleop/share/apro_teleop/config/keyboard_pair_demo_params.yaml
```

(파라미터를 그대로 쓰려면 `--params-file` 생략 가능 — 기본값 D=0.45m, v_max=0.3m/s)

---

## 3. 키 매핑

### COMBO 모드 (기본)
| 키 | 동작 |
|---|---|
| `w` / `s` | 전진 / 후진 (둘 다) |
| `a` / `d` | 좌 / 우 횡이동 (둘 다) |
| `q` / `e` | 페어 중심 좌 / 우 회전 (운동학 보정) |
| `z` / `c` | 속도 scale −10% / +10% |
| `1` / `2` | lift / lower (둘 다 동시) |
| `space` | 즉시 정지 |
| `Enter` | 자동 시퀀스 실행 |
| `m` | FOLLOWER 모드 전환 |

### FOLLOWER 정렬 모드 (leader 멈춤, follower 만)
| 키 | 동작 |
|---|---|
| `i` / `k` | follower 전진 / 후진 |
| `j` / `l` | follower 좌 / 우 횡이동 |
| `u` / `o` | follower 자체 회전 좌 / 우 |
| `space` | 즉시 정지 |
| `m` | COMBO 모드 복귀 |

(미세 정렬용으로 `follower_align_scale=0.5` 자동 적용 → max_linear=0.15m/s)

---

## 4. 시작 정렬 절차

1. 두 로봇을 **같은 방향**으로 정렬 (yaw 동일)
2. 두 로봇 본체 중심 사이 거리 = `pair_axis_distance` (기본 0.45m) — **줄자로 확인**
3. 거리 차이 5cm 초과 시 `keyboard_pair_demo_params.yaml` 의 `pair_axis_distance` 값을 수정 + 재빌드
4. 미세 정렬은 FOLLOWER 모드 (`m` 키) 로 진행

---

## 5. 자동 시퀀스 (Enter 키)

`config/demo_sequence.yaml` 에 정의 (수정 가능):

1. 정면 80cm 전진
2. 양쪽 동시 lift
3. 후진 80cm
4. 오른쪽 90° 페어 회전
5. 정면 80cm
6. 오른쪽 90° 페어 회전
7. 정면 80cm
8. 왼쪽 90° 페어 회전
9. 정면 60cm
10. 양쪽 동시 lower

각 step 사이 자동 0.5s 정지. 거리/각도는 leader `/odom` 누적값 기준
(`sequence_timeout_factor=1.5` 안전 timeout).

**시퀀스 중에도 Space 키 = 즉시 abort.**

---

## 6. 안전

- 키 입력 정지 시 `vx/vy/wz=0` 발행 (zero Twist). 추가로 can_bridge_node 의
  `cmd_timeout_s=0.2` 안전망이 200ms stale 명령 발생 시 zero 강제.
- 시퀀스 timeout 발생 시 자동 정지 + 다음 step 진행 (사용자 결정에 따라
  Space 로 전체 abort 권장).
- lift_align 노드 우회 — **차량 위에서 lift 시연 금지** (정렬 검증 없음).
- 첫 시연 전에 **빈 공간**에서 시퀀스 한 번 dry-run 권장.

---

## 7. 한계 (시연 평가 대응)

- 폐루프 위치제어 없음 — 휠 슬립으로 step 누적 시 ±5~10cm drift 가능
- 두 로봇의 모터 응답 차이로 회전 후 페어 거리 약간 변동
- AMCL/lift_align/order_queue 흐름은 별도 영상 또는 ADR 문서로 보강

---

## 8. develop 머지 금지

이 노드는 시연 전용. 운영 흐름 (`apro_waypoint_follower` + `mqtt_client_node`)
과 동시에 띄우면 cmd_vel 토픽 충돌. 시연 후 본 브랜치는 그대로 보존.
