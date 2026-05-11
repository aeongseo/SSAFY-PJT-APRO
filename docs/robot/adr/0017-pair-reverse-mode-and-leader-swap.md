# ADR-0017: 페어 Reverse Mode + Leader 동적 Swap

**상태**: 채택 (2026-05-08)

## 배경

ADR-0006의 미해결 사항인 "Follower 추종 모델 명확화"와, 페어가 차량을 들고 진입/복귀할 때의 진행 방향 변경 처리 메커니즘을 함께 결정해야 한다.

### 시연 시나리오

```
[입차]   대기구역(B3) → 통로(B4) → 주차구역(C4)        forward 진행
[픽업]   C4에서 페어가 차량 하부로 진입 후 차량 리프팅
[복귀]   C4 → C3                                       reverse 진행 (주차구역 빠져나감)
         C3에서 페어 + 차량 강체 90° 턴 (Phase 2 항목)
         C3 → ... → 출구                              forward 진행
```

복귀 시 페어가 차량 들고 본체 회전을 하면:
- 차량 슬립 위험 (메카넘 휠 + 강체 회전 시 비대칭 휠 슬립)
- 회전 공간 부족 (페어+차량 길이 ~1.1m, 시연장 격자 0.4m × 0.6m로 in-place 180° 회전 공간 부족)

따라서 **본체 yaw 유지 + reverse 모드 추종**이 시연 안전성 측면에서 적합하다.

## 결정

세 가지 결정을 함께 박제:

1. **Follower 추종 모델 = Model Y** (ADR-0006 미해결 항목 close)
2. **Reverse mode** = 본체 yaw 유지 + Pure Pursuit vx 음수 지원
3. **Leader 동적 swap** = 서버가 mission마다 leader 토큰을 명시 (진행 방향 앞쪽 로봇)

### 1. Follower 추종 모델 — Model Y

**Follower는 path를 받지 않는다**. 입력은 다음만:
- 자기 amcl_pose (자기 측위)
- Leader의 amcl_pose (`/pair/leader_pose` 구독)

Follower는 leader 본체 frame 기준 일정 offset (예: `(-0.45, 0)`)에 자기 위치를 유지하는 **상대 위치 컨트롤러**를 운용한다. 강체 결합된 페어가 차량을 들고 함께 움직이는 동작에 적합.

#### Model X(속도 미러링) 거부 사유

- Leader cmd_vel을 그대로 미러링하면 두 로봇의 본체 yaw·vx·vy가 동일하다고 가정
- 강체 결합 + 회전 시 leader/follower 각자의 위치에 따른 접선 속도가 다름 → cmd_vel 미러링은 부정확
- Follower 자기 측위로 검증하지 않으면 누적 오차 + 비대칭 휠 슬립 시 페어가 떨어짐

#### Model Y의 장점

- Follower 자기 측위가 ground truth → 추종 정확도 ↑
- ESTOP 등 비상 상황: leader cmd_vel = 0 → leader_pose 변화 없음 → follower 자동 정지
- **Follower의 task state 관리 불필요** (path 추종 책임 없음 → ESTOP·mission 변경 시 race condition 회피)

### 2. Reverse Mode — 본체 yaw 유지

페어가 차량 들고 후진 시:
- 두 로봇 본체 yaw 그대로 유지 (페어 결합 강체)
- Leader 로봇이 `vx < 0`으로 path 추종 (Pure Pursuit reverse mode)
- 메카넘 휠이라 본체 회전 없이 후진 가능

#### Pure Pursuit reverse mode 명세

```
ω = 2 · vx · sin(α) / Ld
α = atan2(lookahead_y - robot_y, lookahead_x - robot_x) - robot_yaw
```

vx 음수 시 ω도 자동으로 부호 반전 → 후진 곡선 추종 가능. **수식은 그대로, vx 부호만 변경**.

#### 거부한 대안

- **본체 180° 회전 후 forward**: 차량 들고 in-place 회전 시 슬립 위험 + 회전 공간 ~0.7m × 0.7m 필요 (시연장 격자에 안 맞음)
- **페어 자체 자동 판단** (서버 명시 X): path 첫 segment 방향 vs robot yaw로 reverse 결정. 약 90° 모호 케이스에서 false positive 위험. 시연 안전성 약함.

### 3. Leader 동적 Swap — 서버 명시

서버가 매 mission마다 페어의 leader/follower 토큰을 명시. **path 진행 방향 앞쪽 로봇 = leader**.

```
[입차 mission]  진행 방향 앞쪽 = robot2  →  leader = robot2, follower = robot1
[복귀 mission]  진행 방향 앞쪽 = robot1  →  leader = robot1, follower = robot2  (swap!)
```

페어는 강체 결합이라 두 로봇의 물리적 위치 변화 없음. swap 의미는 "어느 로봇이 path 추종 책임을 가지는가"의 토큰 변경.

#### Swap의 효과

- "Leader = 진행 방향 앞장" 일관성 (의미적 자연스러움)
- Follower 컨트롤러: "leader 본체 frame 기준 (-0.45, 0)에 self 유지"가 forward·reverse 무관하게 같은 의미 (offset 부호 변경 불필요)
- Follower는 path 모르므로 mission 간 자연스러운 leader transfer

#### 거부한 대안 — Leader 고정 + bool reverse만

- Leader 고정 시 reverse path에서 follower가 진행 방향 앞쪽에 위치하게 됨 → "leader = 앞장" 직관 깨짐
- Follower 추종 컨트롤러가 forward·reverse에 따라 offset 부호 분기 필요 (코드 복잡)
- 의미적 자연스러움 + 미래 multi-pair 확장성에서 동적 swap이 우월

### 4. 메시지·토픽 구조

#### `apro_interfaces/WaypointPath` (변경)

```
std_msgs/Header header
string order_id
Waypoint[] waypoints
bool reverse           # 신규: 추종 방향. default false (forward)
```

#### `apro_interfaces/PairRole` (신규)

```
std_msgs/Header header
string pair_id
string leader_id       # 진행 방향 앞쪽 로봇 ID
string follower_id     # 진행 방향 뒤쪽 로봇 ID
```

#### 토픽 구조

| 토픽 | 발행 | 구독 | 의미 |
|---|---|---|---|
| `/pair/role` | 서버 | 두 로봇 모두 | mission마다 role 토큰 |
| `/<leader_id>/follower/path` | 서버 | leader 로봇만 | path + reverse flag |
| `/<robot_id>/amcl_pose` | 각 로봇 | leader는 mirror해 `/pair/leader_pose` 발행 | 자기 측위 |
| `/pair/leader_pose` | leader (자기 amcl_pose mirror) | follower | follower 추종 입력 |
| `/<robot_id>/cmd_vel` | 각 로봇 | 자기 STM32 | 모터 명령 |
| `/pair/emergency_stop` | 누구든 | 두 로봇 모두 | 비상 정지 브로드캐스트 |

### 5. VDA5050 매핑

서버가 VDA5050 order ↔ ROS2 메시지 변환 책임.

#### Forward path

```json
{
  "orderId": "park_request_001",
  "manufacturer": "apro",
  "serialNumber": "robot2",      // leader serialNumber
  "edges": [
    {"edgeId": "B3_B4", "actions": []},
    {"edgeId": "B4_C4", "actions": []}
  ]
}
```

Forward는 default. `actions: []`로 비움.

#### Reverse path

```json
{
  "orderId": "exit_001",
  "manufacturer": "apro",
  "serialNumber": "robot1",      // 새 leader (이전 follower)
  "edges": [
    {
      "edgeId": "C4_C3",
      "actions": [
        {
          "actionId": "set_motion_mode_001",
          "actionType": "setMotionMode",
          "blockingType": "HARD",
          "actionParameters": [
            {"key": "mode", "value": "reverse"}
          ]
        }
      ]
    }
  ]
}
```

#### Pair role assignment (VDA5050 vendor extension)

첫 노드 actions에 `setPairRole` vendor action으로 명시:

```json
"actions": [
  {
    "actionType": "setPairRole",
    "blockingType": "HARD",
    "actionParameters": [
      {"key": "role", "value": "leader"},
      {"key": "pairId", "value": "pair_AB"}
    ]
  }
]
```

서버 어댑터가 VDA5050 → ROS2 변환:
- `setMotionMode mode=reverse` → `WaypointPath.reverse = true`
- `setPairRole role=leader, pairId=...` → `/pair/role` 토픽 + 해당 로봇에 path 발행

### 6. 자동 규칙 — "주차구역 빠져나감 = reverse 자동 부여"

서버 mission scheduler 측 규칙:

| Mission 종류 | 첫 segment direction |
|---|---|
| 입차 (대기→주차구역) | forward |
| 픽업 후 빠져나감 | **reverse 자동** |
| 내림 후 빠져나감 | **reverse 자동** |
| 통로 이동 | forward |

이는 순수 서버 로직 — 로봇 측 코드는 명시된 reverse flag만 따른다.

## 결과

### 신규/변경 코드

- `apro_interfaces/WaypointPath.msg`에 `bool reverse` 필드 추가
- `apro_interfaces/PairRole.msg` 신규 메시지
- `apro_waypoint_follower/follower_node.py`에 reverse mode 처리 로직 (vx 부호 변경 + role 인식)
- 신규 노드 `apro_pair_follower` — Model Y 상대 위치 컨트롤러 (follower 전용)

### Phase 분할

- **Phase 1.5** (다음 라운드): 본 ADR의 1·2·3·4번 구현 (Model Y, reverse mode, leader swap, 메시지 구조)
- **Phase 2**: ROTATE 액션 + 페어 회전 컨트롤러 (별도 ADR로 박제 예정)

### 책임 분리

- **서버**: leader/follower 토큰 결정 + reverse flag 결정 + VDA5050 ↔ ROS2 변환
- **로봇 측**: 받은 role/path/reverse를 그대로 적용 (자율 판단 X → 시연 안전성)

## 재발 방지 학습

- ADR-0006 미해결 항목이 길게 미뤄진 이유: Model X vs Y의 차이가 명세 수준에서 모호 + follower의 정확한 입력 정의 추상적
- 본 ADR로 명확화: **Follower의 입력은 leader의 amcl_pose뿐 (path X)**
- ADR-0006의 "follower 자기 측위 필수" 원칙의 정확한 구현
- ADR-0015·0016 학습 (PoC 단순화의 비용)을 따라 reverse mode 결정도 자동 판단(단순화)이 아닌 서버 명시(안전 우선)로 채택

## 박제 우려사항

- **Leader 사망/통신 끊김 시 failover** — ADR-0006의 "leader 이탈 시 follower 승격" 명세는 PoC에서 미구현. follower가 path를 모르므로 즉시 승격 불가. failover 시점에 서버가 새 leader에 path 발행 + role swap 필요. Phase 2 또는 별도 ADR에서 다룸.
- **Pair role 결정의 정확성**: 서버가 진행 방향과 두 로봇 위치를 정확히 파악해야 leader 결정. 서버 측 페어 상태 관리 정밀도 검증 필요.
- **Multi-pair 환경에서 namespace**: `/<robot_id>/...` namespace로 격리 가정. 명명 정책 통일 필요.
- **`/pair/leader_pose` 발행 빈도**: leader의 amcl_pose 그대로 mirror할지 (5Hz) vs 자체 보간 (20Hz). 페어 동기화 정밀도와 trade-off — 시연 검증 후 결정.
- **Reverse 곡선 추종의 안정성**: Pure Pursuit reverse는 forward보다 제어 이론상 덜 안정적. 시연 path는 직선 + 짧은 reverse로 한정. 곡선 reverse는 Phase 2에서 추가 검증.
