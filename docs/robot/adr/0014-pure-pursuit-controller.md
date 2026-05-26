# ADR-0014: Pure Pursuit 컨트롤러 설계 결정

**상태**: 채택 (2026-04-30)

## 배경

ADR-0005에서 경로 추종 컨트롤러의 자체 구현이 결정됐다. 메카넘 휠 4륜(28cm × 32cm), 격자 통로 구조(ADR-0011), 페어 동기화 호환성(ADR-0006)을 고려해 컨트롤러의 알고리즘 변형, 회전 처리 범위, lookahead 전략, 입력 형식을 확정해야 한다.

본 결정 시점까지 박제된 사항:
- 메카넘 휠 4륜, 가로 28cm × 세로 32cm (vx, vy, ωz 3 DoF 제어 가능)
- 시연장은 격자 통로 구조로 가로 마커 간격 ~40cm, 세로 ~60cm (ADR-0011)
- 경로 이탈 임계치 30cm에서 정지 (ADR-0013)
- 페어는 leader-follower 구조, follower는 자기 측위 필수 (ADR-0006)

## 결정

### 1. Pure Pursuit 변형: 일반형(vy=0)으로 시작

Phase 1에서는 표준 pure pursuit을 사용하고 vy는 0으로 고정한다. 메카넘 휠의 측면 이동 자유도는 Phase 2에서 cross-track error 보정 용도로 선택적으로 활용한다.

```
vx = target_linear_velocity (파라미터)
vy = 0
ωz = 2 * vx * sin(α) / Ld
  단, α: lookahead point의 heading angle
       Ld: lookahead distance
```

### 2. 회전 처리: 인터페이스만 정의, 구현은 다음 세션

Waypoint 메시지에 액션 타입 필드(`MOVE` / `ROTATE` / `STOP`)를 포함한다. 이번 세션에서는 `MOVE`만 구현하고, `ROTATE` 수신 시 정지 후 미구현 경고 로그를 발행한다. 90도 급회전(원호 회전 또는 자전)은 페어 동기화 세션에서 구현한다.

### 3. Lookahead Distance: 고정 0.4m

ROS2 파라미터 `lookahead_distance`로 노출하되 기본값은 0.4m로 고정한다. 시연장 가로 마커 간격(40cm)과 일치시켜 lookahead point가 자연스럽게 다음 마커 근처에 형성되도록 한다 (ADR-0011 연계). 적응형(속도 비례, 곡률 적응)은 검증 후 Phase 2에서 도입을 검토한다.

### 4. Waypoint 입력 형식: 커스텀 메시지 토픽

`apro_interfaces` 패키지에 `Waypoint.msg`, `WaypointPath.msg`, `FollowerStatus.msg`를 신규 정의한다. 액션 서버 대신 토픽 기반 단방향 명령 + 상태 보고 구조를 채택해 디버깅 용이성을 확보한다. VDA5050의 `order` 메시지 구조(`nodes[]` 시퀀스 + 노드별 액션)와 매핑 가능한 형태로 설계한다.

### 5. 구현 언어: Python (`rclpy`) 단일 채택

페어 동기화의 ms 단위 정밀도는 STM32 펌웨어 + 시계 동기화가 담당하므로 RPi5 측 ROS2 노드는 소프트 실시간 영역(ADR-0006). Python으로 충분하다. C++ 부분 포팅은 다음 메트릭 측정 후 표적 도입:

- 제어 루프 지터 표준편차 > 5ms
- e-stop leader→follower 전파 시간 > 20ms
- 두 로봇 cmd_vel timestamp 차이 임계 초과

## 결과

### 신규 패키지

- **`apro_interfaces`** (메시지 전용, ament_cmake): `Waypoint`, `WaypointPath`, `FollowerStatus`
- **`apro_waypoint_follower`** (rclpy 기반 단일 노드, ament_python)

### 노드 인터페이스

| 토픽 | 타입 | 방향 | QoS |
|---|---|---|---|
| `/follower/path` | `apro_interfaces/WaypointPath` | sub | Reliable, KeepLast(1), Transient Local |
| `/amcl_pose` | `geometry_msgs/PoseWithCovarianceStamped` | sub | Reliable, KeepLast(10) |
| `/cmd_vel` | `geometry_msgs/Twist` | pub | Reliable, KeepLast(1) |
| `/follower/status` | `apro_interfaces/FollowerStatus` | pub | Reliable, KeepLast(10) |
| `/follower/lookahead` | `geometry_msgs/PointStamped` | pub | BestEffort, KeepLast(1) |

### 파라미터

```yaml
apro_waypoint_follower:
  ros__parameters:
    lookahead_distance: 0.4         # m
    target_linear_velocity: 0.2     # m/s
    max_angular_velocity: 1.0       # rad/s, 안전 클램프
    goal_tolerance: 0.05            # m, 마지막 waypoint 도착 판정
    waypoint_tolerance: 0.15        # m, 중간 waypoint 통과 판정
    cross_track_error_threshold: 0.30  # m (ADR-0013)
    control_frequency: 20.0         # Hz
    map_frame: "map"
    base_frame: "base_link"
```

### 노드 상태 머신

```
        ┌─────────┐
        │  IDLE   │◄──────────────────┐
        └────┬────┘                    │
             │ /follower/path 수신      │
             ▼                          │
       ┌──────────┐                     │
       │FOLLOWING │                     │
       └────┬─────┘                     │
            │                            │
   ┌────────┼─────────┬──────────┐      │
   ▼        ▼         ▼          ▼      │
[도착]  [이탈>30cm] [ROTATE]  [STOP]    │
   │        │         │          │      │
   ▼        ▼         ▼          ▼      │
ARRIVED  DEVIATION UNSUPPORTED  IDLE    │
   │        │         │                  │
   └────────┴─────────┴─────────────────┘
        모두 cmd_vel zero 발행
```

### 안전장치

- cross-track error > 30cm (ADR-0013) 시 cmd_vel zero + status에 `STOPPED_DEVIATION` 보고
- max_angular_velocity로 ωz 클램프

### Phase 2 확장 여지

- vy를 사용한 메카넘 변형 (cross-track 보정)
- 적응형 lookahead (속도 비례 또는 곡률 적응)
- 회전 모드 구현 (ROTATE 액션)
- 성능 메트릭 초과 시 표적 C++ 포팅

## 고려했던 대안

- **메카넘 변형 즉시 도입**: cross-track 보정에 vy를 사용하면 직선 이탈 시 빠른 합류가 가능하나, 페어 동기화에서 leader/follower의 vy를 일관되게 동기화해야 차량 비틀림을 막을 수 있어 페어 모델 설계가 복잡해진다. 일반형으로 페어 동기화까지 안정화한 뒤 단계적으로 도입.
- **`nav_msgs/Path` 표준 사용**: ROS2 표준이라 RViz2 시각화가 자유로우나 회전 플래그·node_id 등 확장 필드를 표현할 수 없다. 시각화는 `/follower/lookahead`와 별도 디버깅 토픽으로 보완.
- **ROS2 액션 사용**: 진행률·취소 표현이 자연스럽지만 디버깅 난이도가 높고 PoC 단계에서 단방향 명령 + 상태 토픽 패턴이 더 단순하다.
- **C++ 즉시 채택**: PoC 단계에서 RT 부담 없음. 페어 동기화의 결정론적 실행은 STM32 펌웨어와 시계 동기화가 담당하므로 RPi5 측은 Python으로 충분. 측정 후 필요 시 표적 포팅이 합리적.
- **고정 대신 속도 비례 lookahead**: PoC 단계에서 vx는 0.2~0.3 m/s 일정 운용 예정이라 적응의 이득이 작다.

## 박제 우려사항

- **WSL2 → RPi5 포팅 시 성능 재검증 필요**: WSL2 image publish 5 Hz 설정 대비 apriltag_node 수신 1 Hz 측정 이슈가 있다. AMCL pose 업데이트 주기가 pure pursuit 제어 주기보다 느릴 경우 추종 지연 발생 가능.
- **AprilTag 검출 빈도 제약**: 회전·고속 이동 중 모션 블러로 검출이 끊기면 AMCL 보정 간격이 벌어져 cross-track error가 커진다. 차량 미적재 상태의 안전 속도 상한을 실측 후 확정.
- **차량 폭 확정 후 임계치 재검토**: 현재 30cm는 ADR-0013 기준값이며 차량 모형 폭과 통로 폭 확정 후 재산정 필요.
