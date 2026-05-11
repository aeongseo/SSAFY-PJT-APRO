# ADR-0015: Cross-track error 측정 방식 — 모든 segment 중 최소 거리

**상태**: 채택 (2026-05-07)

## 배경

ADR-0013(경로 이탈 30cm 정지)은 측정 방식을 "현재 pose에서 가장 가까운 경로 점까지의 거리"라고만 명시했고 구현 디테일은 미정의 상태였다. ADR-0014에서 `apro_waypoint_follower` 컨트롤러를 박제할 때 PoC 단순함 우선 원칙에 따라 **단일 segment 기준**으로 cross-track을 측정하기로 시작했다.

- 첫 구현: `seg = (current_index, current_index + 1)` (robot이 가야 할 다음 선분)
- "robot에 가장 가까운 segment 탐색"은 Phase 2 개선 항목으로 미뤄둠

이 단순화는 직선 path와 단위 테스트(0.02초 12개)에서는 문제가 없었으나, **closed-loop kinematic 통합 테스트에서 두 차례의 false positive 자동 정지**를 일으켜 본 ADR로 측정 방식을 변경한다.

## 디버깅 여정

### 1차: 즉시 `STOPPED_DEVIATION` (cte = 0.99m)

증상:
- path 발행 후 ~50ms만에 cross-track 0.99m로 임계 30cm 초과 → 자동 정지
- robot은 path 시작점 (0, 0)에 있는데 path와 1m 떨어진 것으로 측정

원인 추적:
- `path[0] = (0, 0)` = robot 시작점 (VDA5050 starting node 의미)
- `waypoint_tolerance(0.15m)` 자동 진행 로직이 첫 tick에서 `robot-waypoint[0]` 거리 = 0 → idx=0 → idx=1 즉시 진행
- 다음 tick에서 segment를 `(current_index, current_index+1) = (1, 0) → (2, 0)`으로 잡음
- robot이 (0.01, 0)이지만 segment (1,0)→(2,0) 기준이라 거리 0.99m로 측정됨

**Fix A**: cross-track segment를 "robot이 방금 통과한 선분" `(idx-1, idx)`로 재정의 (idx=0 예외 처리).

결과: 즉시 STOPPED 사라짐. 약 10초간 정상 추종.

### 2차: 곡선 진입 시 `STOPPED_DEVIATION` (cte = 0.303m)

증상:
- (2, 0) waypoint를 지나 90도 좌회전 곡선 진입 시점에 cte=0.303m로 임계 0.30m 미세 초과 → 자동 정지
- robot은 path 근처에 있지만 단일 segment 기준으로는 충분히 가까이 있지 않은 것으로 측정

원인 추적:
- Pure Pursuit의 일반적 특성: 곡선 진입 직후 일시적으로 path 외부로 약간 벗어남 (closed-loop가 보정함)
- 단일 segment 기준이면 robot이 새 segment 영역으로 넘어가는 순간, 이전 segment까지의 거리가 일시적으로 임계 가까이 커짐
- ADR-0013 원문은 "가장 가까운 **경로 점**" — 즉 모든 segment 중 최소 거리가 본래 의도

**Fix C (본 결정)**: cross-track 측정을 모든 path segment 중 최소 거리로 변경.

### 3차 검증

Fix C 적용 후 통합 테스트:
- T+0s: 노드 시작 → T+1s path 발행 → **T+19.7s ARRIVED** ✓
- 직선 + 90도 코너 + 직선을 false positive 없이 정상 추종
- ADR-0013 안전 정책 그대로 유지 (임계 30cm 변경 없음)

## 결정

`apro_waypoint_follower._control_loop`의 cross-track 계산을 다음과 같이 변경한다:

```python
if len(waypoints_xy) >= 2:
    cte = min(
        cross_track_error((rx, ry), waypoints_xy[i], waypoints_xy[i + 1])
        for i in range(len(waypoints_xy) - 1)
    )
else:
    cte = euclidean_distance((rx, ry), waypoints_xy[0])
self.last_cross_track_error = cte
```

이는 ADR-0013의 "현재 pose에서 가장 가까운 경로 점까지의 거리" 명세를 정확히 구현한다.

`current_index` 진행 로직(`waypoint_tolerance` 기반)은 cross-track 측정과 분리되어 그대로 유지된다.

## Phase 1으로 승격된 이유

ADR-0014에서 본 항목은 "**Phase 2 확장 여지** — Cross-track 정확화"로 미뤄두었다. 그러나 통합 테스트(closed-loop kinematic 시뮬, 곡선 path 포함)가 단일 segment 기준의 false positive를 즉시 드러내면서 Phase 1 필수 항목으로 승격되었다.

## 재발 방지 학습

### 함정 1: PoC 단순화의 비용

**"단일 segment cross-track"은 직선 path에선 무해하지만 곡선 진입 시 false positive를 만든다.**

- **Why**: 단순화는 Phase 1 박제 시점에 비용이 안 보였지만, 통합 테스트 단계에서 디버깅 2 라운드를 강제했다.
- **How to apply**: PoC 단순화는 **명세 정확 구현 후 측정 결과를 보고** 적용해야 안전. 명세 위반을 단순화로 시작하면 false positive가 디버깅 단계에서 드러나 비용이 크다.

### 함정 2: VDA5050 starting node + 인덱스 진행 의미 충돌

**`path[0]`=robot 시작점 컨벤션과 `waypoint_tolerance` 자동 진행 로직이 결합하면 첫 tick에서 idx가 즉시 진행된다.** 이때 cross-track segment 정의가 모호하면 false positive 발생.

- **Why**: VDA5050은 starting node를 path에 포함시킨다. follower의 인덱스 진행은 "도달한 waypoint 통과" 의미인데, 시작점은 자동 통과되는 특수 케이스가 된다.
- **How to apply**: **인덱스 진행 로직과 cross-track 측정 로직은 의미적으로 분리해서 설계**할 것. cross-track은 "robot이 path 어디에 있느냐"의 측정이고, 인덱스는 "다음 향할 곳"이며 둘은 독립이어야 한다.

### 함정 3: 단위 테스트의 한계

**`cross_track_error` 함수 자체는 12개 단위 테스트를 통과했지만, multi-segment + 곡선 진입 시나리오는 미검증이었다.**

- **Why**: 단위 테스트는 함수 단위 검증만 보장한다. 함수 호출 패턴(어떤 segment를 어떤 시점에 넘기는지)은 노드 통합 동작에서 결정되며 단위 테스트로 잡히지 않는다.
- **How to apply**: ADR로 박제된 알고리즘 명세는 **명세 자체를 구현하는 함수**(예: `path_cross_track_error(robot, waypoints)`)로 추출하고 multi-segment 시나리오까지 단위 테스트로 검증할 것. 본 ADR에 이어 단위 테스트 회귀 케이스 추가가 후속 작업으로 박제된다.

## 고려했던 대안

- **임계치 완화 (0.30 → 0.40+ 또는 디바운스 추가)**: false positive를 숫자로 막는 임시 fix. ADR-0013(안전 정책)을 약화시키므로 거부.
- **Path 정의 변경 (path에서 robot 시작점 제외)**: VDA5050 starting node 컨벤션과 깨짐. 서버↔로봇 통합 시 변환 부담 증가. 거부.
- **인덱스 진행 조건 강화 (예: "robot이 segment 영역 안에 있을 때만 진행")**: 코드 복잡도 증가, edge case 많음. 거부.
- **단일 segment + 디바운스**: 디바운스로 일시적 초과는 흡수 가능하지만 ADR-0013의 "단일 샘플 트리거" 정신에 위배. 거부.

## 박제 우려사항

- **N(waypoints 수)이 매우 큰 경우** O(N) 매 tick은 부담될 수 있다. PoC 시연(N≈10)에선 무해(20Hz × 10 = 200 calc/s). multi-pair 시나리오 또는 N>1000 환경에서는 spatial index(KD-tree 등) 또는 current_index 주변 window 한정 탐색 도입을 재검토할 것.
- 본 ADR은 cross-track **측정**만 다룬다. cross-track **보정**(메카넘 변형 vy 사용 등)은 ADR-0014의 Phase 2 확장 여지에 그대로 남는다.

## 후속 작업

- **단위 테스트 회귀 케이스 추가** (함정 3 직접 대응): `pure_pursuit.py`에 `path_cross_track_error(robot_xy, waypoints_xy)` 함수로 추출 후 `test_pure_pursuit.py`에 multi-segment + 곡선 진입 시나리오 케이스 박제.
