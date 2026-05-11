# ADR-0016: Pure Pursuit lookahead — 선분 보간으로 변경

**상태**: 채택 (2026-05-08)

## 배경

ADR-0014에서 PoC 단순함 우선으로 lookahead 알고리즘을 "단순 waypoint 선택" 방식으로 채택했다.

- 후보: waypoint 점만 사용
- 선택 규칙: robot에서 `lookahead_distance` 이상 떨어진 첫 waypoint 반환
- waypoint 간격(40cm, ADR-0011)과 `lookahead_distance`(0.4m)가 일치하도록 설계

이 단순화는 직선 path와 단위 테스트에서는 무리 없이 동작했고 ADR-0014 단계에서 통과했다.

그러나 RViz2 시각화 단계(2026-05-08)에서 사각형 한 바퀴 path(9 waypoints, 4개 90도 코너)를 closed-loop kinematic 시뮬로 추종한 결과, lookahead point가 매 waypoint마다 **이산적으로 점프**해 사용자 시각적으로 인지됐고, 코너 진입·통과 시 **갑작스런 큰 회전 + 그 후 삐끗거리는 보정** 패턴이 관찰됐다.

## 디버깅 여정

### 시나리오 분석 (코너 (1,0)→(2,0)→(2,1) 통과)

| robot 위치 | `current_index` | lookahead | α (rad) | ω (rad/s) |
|---|---|---|---|---|
| (1.85, 0) | 2 (idx 곧 진행) | (2, 0) | ~0 | ~0 (직진) |
| (1.86, 0) idx 진행 | 3 | **(2, 1)** | 1.43 | **2·0.2·sin(1.43)/0.4 = 0.99 → clamp 1.0** |
| (2.0, 0.65) | 3 | **(2, 2)** (점프) | π/2 | 1.0 |
| (2.0, 0.85) | 4 (idx 진행) | (2, 2) | π/2 | 1.0 |

원인:
1. **waypoint 점만 후보** → lookahead 이산 점프
2. **α step change** (예: 0 → 1.43 한 tick 안에) → **ω step change** (0 → 1.0)
3. fake_pose의 **단순 unicycle 모델**이 cmd_vel을 가속도 없이 즉시 반영 → 시각적 jerky motion
4. 곡선 통과 후 **다음 waypoint로 또 점프** → ω 다시 변화 → "삐끗거리는 보정" 패턴

## 결정

**선분 보간 Pure Pursuit 채택**. lookahead 후보를 waypoint 점이 아닌 path 위 임의의 점으로 확장.

알고리즘 (`find_lookahead_point_on_path`):
1. 모든 path segment에 대해 robot의 수직 투영점을 계산하고, **가장 가까운 segment의 투영점** `(cx, cy)`를 선택
2. `(cx, cy)`에서 path를 따라 forward로 `lookahead_distance` 진행한 점을 lookahead로 반환
3. path 끝까지 거리를 못 채우면 마지막 waypoint 사용

```python
def find_lookahead_point_on_path(robot_xy, waypoints_xy, lookahead_distance):
    # 1. 모든 segment에 대해 수직 투영 → closest segment + closest_t 결정
    # 2. 투영점에서 path 따라 lookahead_distance 진행 → 보간된 (x, y) 반환
    # 3. fallback: 마지막 waypoint
```

이는 표준 Pure Pursuit 구현이며 ADR-0014의 단순 waypoint 선택을 대체한다.

## current_index slicing 제거

기존 `follower_node._control_loop`:
```python
future_waypoints = waypoints_xy[self.current_index:]
lookahead = find_lookahead_point((rx, ry), future_waypoints, ...)
```

변경:
```python
lookahead = find_lookahead_point_on_path((rx, ry), waypoints_xy, ...)
```

근거: 새 알고리즘이 가장 가까운 segment를 동적으로 찾으므로 사전 slicing 불필요. `current_index`는 status 보고와 `waypoint_tolerance` 인덱스 진행 로직에 그대로 사용.

## 결과

- lookahead point가 robot 진행과 함께 **연속적**으로 이동
- α 변화가 부드럽고 ω의 step change 제거 → 곡선 추종이 매끄러움
- 사각형 한 바퀴 시뮬에서 코너 통과 시 jerky motion 사라짐
- 단위 테스트 6개 추가:
  1. 직선 path 중간 robot
  2. path 외부 robot (수직 투영)
  3. **segment 경계 넘기 (회귀: 코너 처리)**
  4. path 끝 fallback
  5. 빈 path
  6. 단일 waypoint
- 기존 `find_lookahead_point` 함수와 그 단위 테스트 2개는 사용처 없음 → 제거

## Phase 1으로 승격된 이유

ADR-0014에서 "**Phase 2 확장 여지** — 적응형 lookahead (속도 비례 또는 곡률 적응)"으로 미뤄둔 항목과 같은 카테고리에 속한다. 그러나 본 결정은 **적응형이 아닌 선분 보간**이며, 표준 Pure Pursuit 구현에 가깝다. RViz2 시각화 단계에서 곡선 path 추종 품질이 시연 가치를 결정하면서 Phase 1으로 승격.

적응형 lookahead(robot 속도나 곡률에 따라 `lookahead_distance`를 동적 조정)는 본 결정과 별개로 Phase 2에 그대로 남는다.

## 재발 방지 학습

ADR-0015 "함정 1: PoC 단순화의 비용"이 lookahead 항목에서도 같은 패턴으로 발생했다.

- **단순 waypoint 선택**은 ADR-0014 단계의 직선 path 단위 테스트에서 통과
- **곡선 path 시각화 단계에서 false 동작** (jerky motion)이 드러남
- 두 번째 fix(ADR-0015 cross-track 측정 → multi-segment min)와 같은 패턴

ADR-0015 학습 재확인: **알고리즘 명세를 PoC 단순함으로 단순화할 때는 곡선·코너·boundary 케이스까지 검증한 후 단순화 적용**. 본 ADR로 lookahead 항목도 표준 알고리즘으로 교정됨.

이번 fix 후 알고리즘 명세 단순화로 false positive를 만든 항목 3건이 모두 해결됨:
- ADR-0015: cross-track error 측정 (단일 segment → 모든 segment 최소)
- ADR-0016: lookahead point 탐색 (단순 waypoint → 선분 보간) ← 본 ADR
- 도착 판정 `current_index >= len-2` 조건 추가 (closed-loop path false ARRIVED 방지)

## 박제 우려사항

- **N(waypoints)이 매우 큰 경우** O(N) 매 tick은 부담될 수 있음. 현재 PoC(N≈9~10)는 무해 (20Hz × 9 = 180 calc/s). multi-pair 또는 N>1000 환경에서는 closest_seg_idx를 이전 tick 기준 +window 한정 탐색으로 최적화 검토.
- **Path self-intersection** (같은 위치를 두 번 지나가는 path)일 경우 closest segment가 잘못 잡힐 수 있음. PoC 시연 path는 self-intersection 없음. multi-pair 시나리오에서 발생 가능 → 추후 검토.
- **Closed loop path** (시작점 = 끝점, 예: 사각형 한 바퀴)에서 robot이 시작점 근처에 있을 때 closest segment가 시작 또는 끝 segment 둘 다 가까움. 현재 PoC는 한 바퀴만 추종 후 ARRIVED라 무해. 다중 바퀴 추종 시 별도 처리 필요.
