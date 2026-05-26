# ADR-0019: 페어 회전 컨트롤러 + 페어 중점 기준 Path 추종

**상태**: 채택 (2026-05-10)

## 배경

ADR-0017에서 `Waypoint.ACTION_ROTATE` 처리 로직을 Phase 2로 미뤄둠. ADR-0014의 "Phase 2 확장 여지" 중 "회전 모드 + 메카넘 변형(vy)"도 같이.

Phase 2 시연 단계의 사용자 시나리오 (5×5 grid):

```
E5 → E4 reverse (차량 들고 슬롯 빠져나옴)
E4 ROTATE 90°
E4 → D4 → C4 forward
C4 ROTATE 90°
C4 → C3 → C2 forward
C2 ROTATE -90°
C2 → B2 forward
```

핵심 동작은 **페어가 차량 들고 무게중심 주위 90° 회전**. 두 로봇이 무게중심 주위 원호 운동하면서 본체 yaw 동기화.

이 동작을 정확히 구현하기 위해 세 단계의 점진적 박제가 필요했음.

## 디버깅 여정

### v1 — 페어 중점 자동 회전 (axis_distance 고정)

알고리즘:
- ROTATE waypoint = leader 위치
- 회전축 = leader 본체 -X 방향 `axis_distance` (= offset/2 = 0.225m). 페어 중점 자동 계산
- leader cmd_vel: `(0, axis_distance·omega, omega)` body frame
- follower는 leader_cmd_vel ff 그대로 적용

**증상**: 회전 transient에 두 로봇 일직선 깨짐 (사용자 image 6 거슬림).

**원인**: ff vy 부호 문제 — leader의 vy는 leader body frame +Y, follower body frame에선 -Y여야 정확. ff 그대로 적용 시 follower가 같은 +Y 방향으로 → P 보정으로 부분 상쇄지만 transient에 위치 어긋남.

### v2 — 임의 회전축 + PairRotation 메시지

알고리즘:
- ROTATE waypoint = 회전축 좌표 (별도 인자로 전달)
- 신규 메시지 `PairRotation` (회전축 + omega + active)
- `compute_pair_rotation_cmd` 일반화 — 임의 회전축 주위 원호 운동 (leader/follower 공용)
- follower는 ff vy 받지 않고 자체 회전 cmd 자체 계산 → vy 부호 문제 회피

**증상**: 두 로봇 일직선 OK. 그러나 사용자 영상에서 leader가 path 마지막 waypoint 좌표까지 도달 후 멈춤. 다음 ROTATE waypoint와 leader 위치 사이 불연속.

**원인**: path waypoints가 leader 좌표 (offset/2 적용)이라 사용자 시나리오 격자 좌표(페어 중점 의미)와 의미 불일치. 사용자 의도는 모든 path 좌표가 페어 중점 도달 좌표.

### v3 — 페어 중점 기준 Path 추종 (채택)

알고리즘:
- **모든 path waypoints = 페어 중점 도달 좌표** (격자 좌표 그대로)
- `follower_node._control_loop`에서 leader 위치 → 페어 중점으로 변환 후 cross-track + 도달 + waypoint 진행 + lookahead 모두 페어 중점 기준
- ROTATE waypoint도 페어 중점 좌표 → 회전축 = 페어 중점 = path 마지막 도달점이라 ROTATE 시 정확 연속

**결과**: 사용자 의도 정확 구현. 격자 좌표(E5, E4, …, B2)가 path 좌표와 그대로 일치. 각 미션 종료 시 페어 중점이 정확히 격자 좌표에 도달, 다음 ROTATE 회전축과 연속.

## 결정

세 가지를 함께 박제:

1. **회전 알고리즘**: `compute_pair_rotation_cmd(current_pose, rotation_center, target_yaw, rotation_omega, yaw_tolerance)` — 임의 회전축 주위 원호 운동
2. **페어 회전 동기화 메커니즘**: `apro_interfaces/PairRotation` 메시지 신규. leader가 회전 시 회전축 + omega + active 발행. follower가 자체 cmd 계산
3. **Path 좌표 의미 통일**: 모든 path waypoints = 페어 중점 도달 좌표. follower_node가 페어 중점 기준 path 추종

### 페어 중점 계산

```python
pair_center_x = leader_x - pair_axis_distance * cos(leader_yaw)
pair_center_y = leader_y - pair_axis_distance * sin(leader_yaw)
```

`pair_axis_distance = pair_offset / 2 = 0.225m`. 페어가 차량 들고 강체 결합된 상태 가정.

### 회전 알고리즘 명세

```python
def compute_pair_rotation_cmd(
    current_pose, rotation_center, target_yaw, rotation_omega, yaw_tolerance
):
    yaw_err = normalize_angle(target_yaw - current_yaw)
    if abs(yaw_err) < yaw_tolerance:
        return (0, 0, 0, True)  # done

    omega_signed = rotation_omega * sign(yaw_err)

    # 회전축 → robot 벡터 (world)
    rx = current_x - rotation_center_x
    ry = current_y - rotation_center_y

    # robot 속도 (world): omega × r (perpendicular)
    v_world_x = -omega_signed * ry
    v_world_y = omega_signed * rx

    # body frame 변환
    vx_body = v_world_x * cos(yaw) + v_world_y * sin(yaw)
    vy_body = -v_world_x * sin(yaw) + v_world_y * cos(yaw)

    return (vx_body, vy_body, omega_signed, False)
```

leader/follower 모두 같은 함수 사용. 같은 회전축, 같은 omega → 페어 강체 회전 정확 구현.

### `PairRotation` 메시지

```
std_msgs/Header header
float64 center_x
float64 center_y
float64 omega
bool active
```

leader가 회전 시 발행, follower가 sub해서 자체 회전 cmd 계산. 일반 ff+P 모드와 분기.

### Path 추종의 페어 중점 변환

`follower_node._control_loop`:
- cross-track: `path_cross_track_error(pair_center, waypoints_xy)`
- 도달 검사: `euclidean_distance(pair_center, waypoints_xy[-1]) <= goal_tolerance`
- waypoint 진행: `euclidean_distance(pair_center, waypoints_xy[idx]) <= waypoint_tolerance`
- lookahead: `find_lookahead_point_on_path(pair_center, waypoints_xy, lookahead_distance)`
- omega: `compute_angular_velocity(pair_center, leader_yaw, lookahead, vx, lookahead_distance)`

leader 본체 yaw는 그대로 (compute_angular_velocity는 body frame 기준).

## 결과

### 신규/변경 코드

- `apro_interfaces/PairRotation.msg` 신규
- `apro_pair_follower.compute_pair_rotation_cmd` 일반화 (임의 회전축)
- `apro_pair_follower` — `/pair/rotation` sub + 회전 모드 분기
- `follower_node` — `_handle_rotate` (회전축 = waypoint 좌표) + `/pair/rotation` 발행 + 페어 중점 기준 path 추종
- `path_publisher` — 5×5 grid 격자 시나리오 (모든 waypoints 페어 중점 좌표)
- `test_pair_follower.py` 회전 단위 테스트 갱신 (임의 회전축 시그니처)

### 시연 검증

5×5 grid 4단계 시나리오 정상 동작 — 각 미션마다 페어 중점이 격자 좌표에 정확히 도달, ROTATE 회전축이 다음 단계 시작점과 연속.

## 재발 방지 학습

### 학습 1: PoC 단순화의 비용 (5건째 누적)

ADR-0015·0016·0017·0018의 패턴이 ROTATE에서도 반복:

| ADR | 단순화 | False 동작 |
|---|---|---|
| 0015 | Cross-track 단일 segment | 곡선에서 false positive |
| 0016 | Lookahead 단순 waypoint | 코너에서 jerky |
| 0017 | 본체 회전 vs yaw 유지 | (회피) 슬립 위험 |
| 0018 | P only | transient lag |
| **0019 v1** | **페어 중점 자동 + ff** | **회전 transient 두 로봇 일직선 깨짐** |

향후 알고리즘 결정 시 **표준 알고리즘 우선 검토** 패턴 5건째 박제.

### 학습 2: Path 좌표 의미의 명확화 가치 (신규)

v2까지 path waypoints가 "leader 좌표 + offset 적용"이었으나, 사용자 시나리오 격자 좌표는 페어 중점 의미. 이 의미 차이가 **ROTATE waypoint와 leader 도달점 불연속** 문제로 드러남.

→ **Path 좌표는 한 가지 일관된 의미로 통일** 필요 (페어 중점 또는 leader 좌표 둘 중 하나). 본 결정: 페어 중점.

**향후 적용 가이드**: 새 메시지·인터페이스 정의 시 좌표의 의미(누구의 어느 위치)를 docstring·ADR에 명시.

### 학습 3: 점진적 박제의 가치

v1 → v2 → v3 점진 진화로 정답 도달. 한 번에 v3로 가려면 (1) 사용자 의도 명확화 + (2) 알고리즘 일반화 + (3) path 의미 통일 모두 미리 알아야 함. 실제로는 시연 결과 + 사용자 피드백 보고 단계별 발견.

→ ADR 박제 시 디버깅 여정을 보존해 다음 결정자가 같은 함정 회피 가능. 본 ADR도 v1·v2 거부 사유를 명시 보존.

## 박제 우려사항

- **회전 시 follower 동기 정밀도**: PoC에선 P 보정 + ff (PairRotation) 방식. yaw 차이 발생 시 P 게인으로 회복. 큰 yaw 차이 발생 가능성 시연 단계 후 별도 검증 필요.
- **회전 중 cross-track 검사 skip**: ROTATE 분기에서 cross-track 검사 skip. 페어가 회전 중 path 외부로 크게 벗어날 수 있음. 회전 시 별도 안전장치 (회전 반경 임계 등) 도입 검토.
- **회전축 = 페어 중점 가정**: ROTATE waypoint = 회전축 = 페어 중점 도달 위치. 만약 회전축이 페어 중점 외 다른 위치 (예: 차량 내 특정 점)이면 별도 처리 필요.
- **Multi-pair 환경**: `/pair/rotation`이 글로벌 토픽. multi-pair 시 namespace 분리 필요 (`/pair_AB/rotation` 등).
- **Reverse 곡선 회전 미검증**: 본 시연은 직선 reverse + 정지 회전. 곡선 reverse 중 회전은 별도 검증 영역.

## 후속 작업

- (선택) Phase 1.5-B-3 Leader swap 실제 시연 — Phase 2 완료로 ROTATE 기반 시나리오에서 swap 효과 검증 가능
- (선택) 페어 lift/lower 액션 시뮬 추가 (`ACTION_LIFT`, `ACTION_LOWER`) — 진짜 픽업 동작 표현
- (선택) RViz 시각화에 회전축 marker 추가 (시각적 디버깅)
- (선택) 통합 테스트 자동화 (launch_testing + pytest)
