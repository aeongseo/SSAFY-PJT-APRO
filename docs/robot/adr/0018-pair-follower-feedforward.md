# ADR-0018: Pair Follower 컨트롤러 — Feedforward + Feedback

**상태**: 채택 (2026-05-09)

## 배경

ADR-0017에서 Follower 추종 모델로 **Model Y** (자기 측위 + 상대 위치 컨트롤러) 채택. Phase 1.5-B-2 시연 단계에서 PoC 단순함 우선으로 단순 P 컨트롤러로 시작:

```python
err = target_pos - self_pos
vx = K * err
```

시각적 검증 결과 두 가지 패턴의 거리 흔들림 발생:

| 시점 | 증상 |
|---|---|
| **Forward 정지 (leader가 (2,0) 도달)** | leader 즉시 정지, follower는 잠시 더 진행 → **거리 0.45m → 0.4m로 좁아짐** |
| **Reverse 출발 (leader 후진 시작)** | leader 즉시 vx=-0.2 발행, follower P 컨트롤러가 위치 오차 누적 후 천천히 반응 → **거리 0.45m → 0.5m로 넓어짐** |

원인: P 컨트롤러는 leader **위치 변화에 반응**이라 inherent latency + 정상 상태 lag (steady-state error) 존재.

## 결정

**Feedforward + Feedback 결합 컨트롤러 채택**.

```python
# Feedforward: leader cmd_vel 직접 전달
ff_vx, ff_vy, ff_omega = leader_cmd_vel

# Feedback: 위치 오차 P 보정
vx = ff_vx + K_lin * err_x_body
vy = ff_vy + K_lin * err_y_body
omega = ff_omega + K_ang * yaw_err
```

### 토픽 구조

신규 토픽 `/pair/leader_cmd_vel`:
- 발행자: leader (`apro_waypoint_follower` `_publish_cmd`에서 mirror)
- 구독자: follower (`apro_pair_follower`)
- 메시지: `geometry_msgs/Twist`
- QoS: Reliable + KeepLast(1)

### 동작 원리

| 상황 | Leader 동작 | Follower 동작 (ff + fb) |
|---|---|---|
| **Forward 출발** | vx=0.2 즉시 발행 | ff vx=0.2 즉시 적용 (P=0) → 동시 출발 |
| **Forward 정지** | vx=0 즉시 발행 | ff vx=0 즉시 적용 (P=0) → 동시 정지 |
| **Reverse 출발** | vx=-0.2 즉시 발행 | ff vx=-0.2 즉시 적용 → 동시 후진 |
| **Steady-state** | vx=0.2 유지 | ff vx=0.2 + P=0 (위치 정확) → 거리 일정 유지 |
| **Transient 위치 오차** | (변화 없음) | ff + P 보정으로 빠르게 catch-up |

ff가 baseline 속도 제공 (latency 회피), P가 위치 오차 보정 (정확도). 표준 leader-follower with feedforward 패턴.

## 결과

- Phase 1.5-B-2 시연 재검증: 동시 출발/정지, 페어 거리 0.45m 안정 유지 (시각적 확인)
- `compute_pair_follower_cmd` 함수로 추출 → 단위 테스트로 회귀 방지
- 신규 단위 테스트 7개 (`test_pair_follower.py`):
  1. 오차=0 + ff=0 → cmd=0
  2. 오차=0 + ff!=0 → cmd=ff (P 0 검증)
  3. 위치 오차 → P 보정만 적용
  4. ff + P 결합 검증
  5. 클램프 (max_lin/max_ang)
  6. yaw 오차 P 보정
  7. 메카넘 vy 측면 보정

## 거부한 대안

- **PID 컨트롤러 (D term 추가)**: leader 속도 변화에 반응. 그러나 D term 노이즈 민감성 + tuning 부담. ff가 더 직접적이고 robust.
- **Predictive control (다음 leader 위치 예측)**: leader 속도 추정으로 미래 위치 예측. 복잡도 큰 데 비해 ff와 큰 차이 없음.
- **K 게인 증가**: K_lin 1.5 → 5.0 같은 큰 게인. 빠른 반응 but oscillation 위험.

## 재발 방지 학습

본 ADR은 ADR-0015·0016·0017의 학습이 반복된 사례:

- ADR-0015: Cross-track 단순 segment → 곡선에서 false positive
- ADR-0016: Lookahead 단순 waypoint → 코너에서 jerky motion
- ADR-0017: 본체 회전 vs yaw 유지 reverse → 본체 회전 거부
- **ADR-0018**: P only → ff + P 결합 ← 본 결정

**공통 패턴**: PoC 단순화가 transient·곡선·경계 케이스에서 false 동작. 표준 알고리즘 (선분 보간, 모든 segment min, ff+fb)이 약간 복잡하지만 정확성 큰 차이.

→ 향후 결정 시 **표준 알고리즘 우선 검토 + PoC 단순화는 transient·곡선 검증 후에만 적용**.

## 박제 우려사항

- **Leader yaw vs follower yaw 차이**: ff vx/vy는 leader body frame 기준. follower body frame과 yaw 차이 있으면 잘못된 frame에서 적용 가능. PoC에서 페어 강체 결합으로 yaw 거의 같다고 가정 (init_yaw 동일 + omega 동기). 큰 yaw 차이 발생 시 별도 frame 변환 필요.
- **Leader 통신 끊김**: ff 정지 → follower의 omega가 P term에만 의존 → 천천히 정지. ESTOP은 별도 채널 (`/pair/emergency_stop`)에서 처리해야 함.
- **다중 페어 환경**: `/pair/leader_cmd_vel`이 글로벌 토픽. multi-pair 환경에서는 namespace 분리 필요 (예: `/pair_AB/leader_cmd_vel`).
- **곡선 추종 시 회전 반경 차이**: leader/follower의 회전 반경이 다르므로 leader_vx 그대로 ff 적용은 부정확 (leader가 안쪽이면 ff vx 부족). 직선 위주 PoC에서 무해. Phase 2 페어 회전에서는 회전 반경 보정 필요.
