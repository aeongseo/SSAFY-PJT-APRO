# ADR-0022: 차량 리프트 정렬 알고리즘 + scan 마스킹 정책

**상태**: 채택 (2026-05-14)

## 배경

페어 로봇이 차량을 들어올리려면 양 측면 바퀴 사이로 진입한 후 다음 3가지 위치 이상에 대응해야 한다:

1. **차량 yaw 비틀림** — 주차된 차량의 진행축이 로봇 진행축과 일치하지 않음
2. **y축 이상** — 로봇이 차량 좌·우축에 대해 횡으로 어긋남
3. **x축 이상** — 로봇의 서보 axis가 좌·우 바퀴 중심과 종으로 어긋남

또한 리프팅 후에는 로봇 좌·우 시야가 차량 바퀴/차체에 막혀 AMCL scan matching 정확도가 떨어질 우려가 있다. 본 ADR은 (a) LiDAR-only 정렬 알고리즘과 (b) 리프팅 중 scan 마스킹 정책을 박제한다.

박제 시점까지 확정된 사항:
- 시연 환경: 로봇 27cm × 30cm, LiDAR 높이 9cm, 서보 측면 중앙(높이 2cm), 리프팅 암 10cm, 시연 바퀴 반지름 12cm
- VDA5050 errorType 6종 중 `alignment_failed` 정의됨 (ADR-0008)
- 페어 채널 정의됨 (ADR-0006)

## 결정

### 1. 하드웨어 기준 좌표 (시연 환경)

base_link 기준:

| 항목 | 값 |
|---|---|
| 로봇 footprint | 27cm (W) × 30cm (L) — 좌·우 ±13.5cm, 전·후 ±15cm |
| LiDAR | (0, 0, 9cm) |
| 서보 1, 2 | (0, ±13.5cm, 2cm) |
| 리프팅 암 도달 (펴진 상태) | y = ±23.5cm |
| 시연 바퀴 반지름 | 12cm |
| **정렬 완료 후 바퀴 중심 목표** | (0, ±35.5cm, 12cm) |

### 2. LiDAR scan plane 바퀴 단면

LiDAR scan plane z=9cm는 바퀴 중심(z=12cm)에서 3cm 아래.

- 단면 원 반지름: `r' = √(R² − Δz²) = √(12² − 3²) = √135 ≈ 11.62cm`
- 35.5cm 거리에서 바퀴 차지 각도: `2·atan(r'/d) = 2·atan(11.62/35.5) ≈ 36.5°`
- 호 길이 상한 (가까운 절반): `π·r' / 2 ≈ 18.3cm`
- 실제 잡히는 호 길이 (시야·해상도 고려): **10 ~ 25cm 범위**

### 3. 정렬 알고리즘

#### 3.1 입출력

```
sub: /scan (sensor_msgs/LaserScan), /lift_align_request (Trigger),
     /pair/peer_align_done (Bool)
pub: /cmd_vel (Twist), /lift_align_status, /pair/self_align_done (Bool)
```

#### 3.2 처리 흐름

```
scan → ROI 클리핑 → 좌/우 분리 → DBSCAN 군집화 → 바퀴 검증 →
중심점 추출 → (dθ, dy, dx) 계산 → P 제어 → 정지 → 재측정 (closed-loop)
```

#### 3.3 핵심 파라미터

| 항목 | 값 |
|---|---|
| ROI 클리핑 (base_link) | x ∈ [−15, +15] cm, \|y\| ∈ [20, 50] cm |
| DBSCAN eps | 2.5 cm |
| DBSCAN min_samples | 3 |
| 바퀴 호 길이 임계 | 10 ~ 25 cm |
| 우선순위 | dθ → dy → dx (yaw 먼저 잡고 평행이동) |
| 제어 주기 | 측정 → cmd_vel 0.3s → 정지 0.2s |
| tolerance | \|dx\| < 1cm, \|dy\| < 1cm, \|dθ\| < 2° |
| timeout | 5s → `alignment_failed` errorType 발동 (ADR-0008) |

#### 3.4 오차 정의

좌·우 군집 중심점 cL = (xL, yL), cR = (xR, yR)이라 할 때:

- `dθ = atan2(yR − yL, xR − xL) + π/2` (차량 좌우축이 로봇 y축과 평행해야 함)
- `dy = (yL + yR) / 2`
- `dx = (xL + xR) / 2`

### 4. 페어 sync

양 로봇 정렬은 **독립 진행**, lift 트리거는 **양쪽 ALIGNED 시점**에 동기:

```
leader  → align done → publish /pair/self_align_done = True
follower → align done → publish /pair/self_align_done = True
양 로봇 모두 peer_align_done 수신 확인 후 /lift_cmd 발행
```

→ 한쪽만 끝나고 lift하면 차량이 한쪽만 들려 미끄러질 위험 차단. 페어 채널은 ADR-0006 패턴 재사용.

### 5. scan 마스킹 (리프팅 중)

리프팅 후 LiDAR 좌·우 시야는 바퀴/차체에 막힘. raw `/scan`을 그대로 AMCL에 넣으면 "벽이 항상 가까이 있다"로 매칭돼 위치 점프 위험.

#### 5.1 정책

- `/lift_cmd = True` 동안 `/scan`의 좌·우 각도 구간을 `inf` 처리하여 `/scan_masked` 발행
- AMCL은 `/scan_masked`를 구독 (launch remap)

#### 5.2 마스크 각도

35.5cm 거리에서 바퀴 차지 각도 ≈ ±18°. 안전 마진 +7°로 **±25°**:

| 마스크 | 각도 범위 |
|---|---|
| 좌측 | 90° ± 25° (= 65° ~ 115°) |
| 우측 | −90° ± 25° (= −115° ~ −65°) |
| 시야 손실 | ≈ 28% (전·후 시야 72% 보존) |

`/lift_cmd = False` 동안에는 마스킹 없이 raw scan 그대로 통과.

### 6. 운영 vs 시연 분리

본 ADR 수치는 **시연 바퀴 (R = 12cm) 기준**. 실차 환경(R ≈ 30cm 등)에서는:

- 바퀴 중심 거리 = 23.5cm + R
- 바퀴 차지 각도 = 2·atan(r'/d) where r' = √(R² − (R − 9)²)
- 마스크 각도 = 차지 각도 + 안전 마진

→ 모든 파라미터는 ROS2 param화. 시연/운영 별 launch 파일 분리.

## 결과

- LiDAR-only 정렬로 case 1~3 (yaw / y / x 이상) 모두 dθ, dy, dx 측정 → 보정 가능
- 페어 sync로 양쪽 미끄러짐 차단
- scan 마스킹으로 AMCL 측위 보호 (28% 시야 손실 vs 잘못된 매칭 방지의 trade-off)

## 박제 우려

- **호 길이 임계 (10~25cm)** 는 시연 바퀴 R=12cm + 거리 35.5cm 가정. 운영 차량 / 다른 거리에서는 재교정 필요
- **마스크 각도 ±25°** — 실 환경에서 차체가 추가 시야를 가리는 경우 더 넓혀야 할 수 있음 (param 조정)
- **tolerance 1cm / 2°** — 리프팅 암 10cm 여유에 비하면 보수적. 미끄러짐 실측 후 완화 가능
- **timeout 5s** — 정렬 시작 시 바퀴 검출 실패가 반복되면 5s 안에 결판. 실 환경에서 6~8s 필요 시 조정
- 정렬 알고리즘은 **단발 페어 (leader-follower 2대)** 전제. 추후 다중 페어 운영 시 페어 식별·간섭 회피 정책 별도 ADR 필요

## 후속 작업

- `apro_lift_align` 패키지 구현 (S14P31A109-130) — 본 ADR §3, §4
- `apro_scan_mask` 노드 구현 (S14P31A109-131) — 본 ADR §5
- AMCL launch에서 `/scan` → `/scan_masked` remap 적용
- 운영 차량 매핑 후 R 파라미터 실측 + launch 분리
