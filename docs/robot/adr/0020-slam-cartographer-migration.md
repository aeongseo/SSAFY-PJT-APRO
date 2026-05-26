# ADR-0020: SLAM stack — Cartographer 마이그레이션

**상태**: 채택 (2026-05-11)

## 배경

ADR-0014~0019의 페어 navigation 시연 완료 후 실 LiDAR(RPLiDAR C1) 기반 매핑 단계로 진입. 초기에는 slam_toolbox + Pure Pursuit Path follower 조합을 채택했으나 매핑 자체가 동작하지 않는 문제가 다음과 같이 누적:

1. **매핑 누적 실패** — odom prior 정적 identity 사용 시 robot motion 추정 안 됨
2. **회전 시 두꺼운 띠 발생** — yaw drift 누적, scan-matching 실패
3. **Message filter dropping (queue is full)** — slam_toolbox 내부 처리 속도가 scan 입력 못 따라감
4. **lifecycle bond 4s timeout** — `nav2_lifecycle_manager`와의 통신 불안정
5. **rf2o LiDAR-only odometry 도입 후에도 회전 추정 부정확** — 매핑 더 망쳐짐

이 시점까지 박제된 결정:
- Robot: 페어 메카넘 AGV (ADR-0006~0019)
- LiDAR: RPLiDAR C1 (실 HW)
- HW 제약: 휠 엔코더 + AprilTag로 운영, IMU 없음 (ADR-0011 연계)

## 디버깅 여정

### 시도 1 — slam_toolbox + 정적 odom (실패)

`mapping.launch.py`에 `odom→base_link` 정적 (0,0,0) TF 발행. 결과: 첫 매핑 영역만 잡히고 robot이 정지 상태로 인식되어 새 영역 추가 안 됨. 원인: slam_toolbox는 외부 odom prior에 강하게 의존. 정적 prior는 motion 0으로 해석됨.

### 시도 2 — slam_toolbox + rf2o_laser_odometry (실패)

rf2o가 `odom→base_link` 동적 발행. 결과: 직진은 어느 정도 추적되나 회전 시 매핑이 두꺼운 띠로 누적. 원인: rf2o의 range-flow 기반 회전 추정 한계 + 손에 든 LiDAR의 motion 분해 부정확.

### 시도 3 — slam_toolbox + fake_odom_publisher (giraffe 패턴, 실패)

이전 `giraffe_bot_slam` 프로젝트(Unity 시뮬 + 매핑 성공)와 동일 setup. fake_odom_publisher가 50Hz로 identity TF 발행. 결과: 여전히 Message filter dropping + 매핑 누적 실패. 원인: giraffe는 Unity 시뮬(가상 LiDAR + ground-truth pose 제공) 환경에서 잘 동작한 것. 실 LiDAR + WSL2 timing 한계 환경에는 부적합.

### 시도 4 — slam_toolbox 파라미터 튜닝 (실패)

`minimum_angle_penalty: 20.0`, `transform_timeout: 1.0`, `use_sim_time: false`, `throttle_scans: 5` 등 종합 튜닝. 결과: dropping 일부 감소, 매핑 누적은 여전히 실패. 원인: slam_toolbox의 message_filter buffer 한계 + 외부 prior 의존도가 본질적 제약.

### 시도 5 (채택) — Cartographer 마이그레이션

이전 RC카 프로젝트(`S14P11A401/slam_mapping`)가 동일 환경(실 LiDAR + WSL2 + 휠 엔코더 미사용)에서 Cartographer 기반 매핑을 성공시킨 사실 확인. 동일 패턴 적용 후 매핑 즉시 정상 동작.

## 결정

**SLAM 알고리즘으로 Cartographer 채택. slam_toolbox 회귀 금지.**

### 선정 근거 비교

| 항목 | slam_toolbox | Cartographer | APRO 적합도 |
|---|---|---|---|
| LiDAR-only 매핑 | 외부 odom prior 의존도 높음 | `use_pose_extrapolator = true` 자체 motion 예측 | Cartographer ★ |
| Scan matching search window | 좁음 (`correlation_search_space` 0.5m) | 넓음 (50cm × 60°) | Cartographer ★ |
| Sensor fusion | EKF 별도 구성 필요 | native `use_odometry` / `use_landmarks` | Cartographer ★ |
| TF lookup timeout | message_filter buffer 한계 | `lookup_transform_timeout_sec` 자체 처리 | Cartographer ★ |
| AprilTag landmark | 별도 EKF 통합 필요 | native `cartographer_ros_msgs/LandmarkList` | **결정적** ★ |

특히 AprilTag landmark의 native 지원이 결정적. APRO는 IMU 부재 환경(ADR-0011 연계)이라 AprilTag landmark constraint가 yaw drift 보정의 핵심 메커니즘이 되어야 함. Cartographer는 별도 EKF 없이 pose graph 최적화에 직접 통합.

### Cartographer 설정 (Phase 1)

`apro_localization/config/cartographer_rplidar_c1.lua` 핵심값:
- `provide_odom_frame = true` (Cartographer가 odom TF 자체 발행)
- `use_odometry = false` (Phase 1: LiDAR-only)
- `use_landmarks = false` (Phase 3에서 활성화)
- `use_pose_extrapolator = true` (motion 자체 예측)
- `TRAJECTORY_BUILDER_2D.max_range = 16.0` (C1 spec)
- 나머지는 RC카 `ydlidar_2d.lua` 검증값 그대로 (motion filter, ceres weight, loop closure 등)

### Phase별 확장 경로

```
Phase 1 (현재 — 시연 완료): LiDAR-only
    use_odometry = false, use_landmarks = false

Phase 2 (S14P31A109-255 apro_can_gateway 완성 후): 휠 엔코더 통합
    use_odometry = true, provide_odom_frame = false
    apro_can_gateway/wheel_odom_node → /odom 발행 → Cartographer prior

Phase 3 (S14P31A109-114 apriltag_ros 연동 후): AprilTag landmark 통합
    use_landmarks = true
    apriltag_ros → tag_to_landmark_node → /landmark
    Cartographer pose graph에 절대 위치 constraint 추가
```

## 결과

### 신규 자산
- `apro_localization/config/cartographer_rplidar_c1.lua` (신규)
- `apro_localization/launch/mapping.launch.py` (Cartographer 패턴으로 재작성)

### 제거된 자산
- `rf2o_laser_odometry/` (외부 clone — Cartographer가 자체 motion 추정)
- `apro_localization/apro_localization/fake_odom_publisher.py` (Cartographer가 odom TF 자체 발행)
- `apro_localization/config/slam_toolbox_params.yaml` (slam_toolbox 미사용)
- `package.xml`에서 `slam_toolbox`, `nav2_lifecycle_manager`, `rf2o_laser_odometry` 의존성

### 시연 검증
- 실내 환경(약 3m × 4m) 매핑 — 깔끔한 단일 선 벽 윤곽
- LiDAR 손에 들고 회전 + 직진 이동 시 누적 매핑 정상
- Message filter dropping 없음
- `map_saver_cli`로 `.yaml` + `.pgm` 저장 가능

## 박제 우려사항

- **휠 odom 통합 시 부호 캘리브레이션** — Phase 2 진입 시 메카넘 4륜 회전 부호와 Cartographer 좌표계 일치 캘리브레이션 필요 (ADR-0021 메카넘 forward kinematics 부호 컨벤션 항목과 연계)
- **AprilTag landmark 통합 시 좌표 일치** — 각 tag의 world pose는 Cartographer map frame과 일치해야 함. tag 배치 후 캘리브레이션 절차 별도 박제 필요 (Phase 3 진입 시)
- **slam_toolbox 회귀 금지** — 같은 환경에서 재시도해도 본질적 차이(외부 odom prior 의존도) 때문에 동일 문제 재발. 새 시도가 필요할 경우 본 ADR의 디버깅 여정 5건 검토 후 진행

## 재발 방지 학습

### 학습 1: SLAM 알고리즘 선택의 환경 의존성

slam_toolbox는 외부 odom prior가 신뢰할 때(예: Unity 시뮬 ground-truth pose, 실 휠 odom + IMU EKF) 매우 안정적. 그러나 실 LiDAR + 손에 든 PoC 시나리오 또는 외부 odom 부재 환경엔 부적합. **알고리즘 선택 시 "표준 = 적합"이 아님 — 환경 적합도를 우선 검토.**

### 학습 2: Reference 프로젝트 우선 점검

`S14P11A401`(이전 RC카 프로젝트)이 동일 환경(실 LiDAR + WSL2 + 휠 엔코더 미사용)에서 Cartographer를 채택한 사실을 시도 5번째에야 발견. **유사 환경 reference 프로젝트의 결정을 가장 먼저 점검**하면 시행착오를 단축할 수 있음.

### 학습 3: 외부 odometry 보조 도입의 트레이드오프

rf2o LiDAR-only odometry는 추가 HW 없이 motion 추정 가능하나, 같은 LiDAR scan에 기반하므로 SLAM과 정보 중복 + 회전 추정 부정확. **단일 sensor를 두 가지 추론에 사용 시 오차 상관관계 검토 필요**. 운영 단계엔 독립 sensor(휠 엔코더, AprilTag) 기반 odom을 표준으로 한다.

## 후속 작업

- (확정) Phase 2 엔코더 odom 통합 — S14P31A109-255 (apro_can_gateway) 완성 후 cartographer lua의 `use_odometry = true` 활성화 + `provide_odom_frame = false`로 전환
- (확정) Phase 3 AprilTag landmark 통합 — S14P31A109-114 작업 시 `tag_to_landmark_node` 추가 + `use_landmarks = true` 활성화
- (선택) 메카넘 회전 부호 캘리브레이션 절차 박제 — Phase 2 통합 후 실측 결과 반영
- (선택) AprilTag tag world pose 캘리브레이션 절차 박제 — Phase 3 통합 후
