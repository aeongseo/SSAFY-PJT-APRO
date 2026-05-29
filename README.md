# S14P31A109 — 스마트 주차 플랫폼

두 대의 자율 AGV가 쌍을 이뤄 차량 모형을 앞뒤로 나눠 들어 올려 자동 주차·출차하는 시스템.
현대위아 APRO 주차 로봇을 레퍼런스로 삼아 핵심 원리(페어 리프팅·LiDAR·VDA5050)를 축소 구현한다.

## 레포지토리 구조

```
S14P31A109/
├── backend/
│   ├── apro/                         # FastAPI + aiomqtt + SQLAlchemy + Alembic
│   │   ├── alembic/                  # DB 마이그레이션
│   │   ├── graph/                    # 경로 그래프
│   │   ├── models/                   # SQLAlchemy ORM
│   │   ├── mqtt/                     # VDA5050 MQTT 핸들러
│   │   ├── routers/                  # API 엔드포인트
│   │   ├── schemas/                  # Pydantic 모델
│   │   ├── services/                 # 비즈니스 로직
│   │   ├── static/
│   │   ├── tests/
│   │   ├── vda5050/                  # VDA5050 변환
│   │   ├── Dockerfile
│   │   ├── alembic.ini
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── requirements-dev.txt
│   │   ├── requirements.txt
│   │   ├── run_dev.py
│   │   ├── seed.py
│   │   └── test_viz.py
│   └── README.md
├── docs/                             # 기획서·ADR·운영 문서
│   ├── backend/
│   │   └── backend_setup.md
│   ├── infra/                        # API·DATABASE·DEPLOYMENT·MQTT·OPERATIONS·TROUBLESHOOTING·final_pjt_plan
│   └── robot/
│       └── adr/                      # Architecture Decision Records (0014~0022)
├── exec/                             # 시연·배포 산출물
│   ├── result_images/
│   ├── DEMO_SCENARIO.md
│   ├── EXTERNAL_SERVICES.md
│   ├── PORTING_MANUAL.md
│   └── initial_dump.sql              # DB 초기 덤프
├── firmware/                         # NUCLEO-F446RE STM32CubeIDE (FreeRTOS 미사용, HAL tick polling)
│   ├── Core/                         # 공용 HAL 설정
│   ├── motor_rolling_clean/          # 메카넘 + CAN + lift 통합 펌웨어 (current)
│   ├── motor_rolling_test/           # 기능별 순차 테스트용 펌웨어 프로젝트
│   └── README.md
├── frontend/
│   ├── apro/                         # Vite + React 19 + MUI + TanStack Query/Table (키오스크·관리자 라우팅 분리)
│   │   ├── public/
│   │   ├── src/
│   │   ├── Dockerfile
│   │   ├── README.md
│   │   ├── eslint.config.js
│   │   ├── index.html
│   │   ├── nginx.conf
│   │   ├── package-lock.json
│   │   ├── package.json
│   │   ├── postcss.config.js
│   │   ├── tailwind.config.js
│   │   ├── tsconfig.app.json
│   │   ├── tsconfig.json
│   │   ├── tsconfig.node.json
│   │   └── vite.config.ts
│   └── README.md
├── infra/                            # 배포 설정 (AWS EC2)
│   ├── mosquitto/                    # MQTT 브로커·ACL
│   ├── nginx/                        # 리버스 프록시·TLS
│   ├── scripts/
│   ├── systemd/                      # apro.service·db-backup·cert-renew
│   └── README.md
├── robot/                            # RPi5 Ubuntu 24.04 + ROS2 Jazzy 워크스페이스
│   ├── scripts/
│   │   ├── systemd/                  # apro-can-setup.service, apro-robot.service
│   │   ├── install_bringup.sh
│   │   ├── setup_external_pkgs.sh
│   │   └── uninstall_bringup.sh
│   ├── src/
│   │   ├── apro_bringup/             # leader/follower RPi 부팅 자동화 launch
│   │   ├── apro_can_bridge/          # RPi5 ↔ NUCLEO SocketCAN 브리지 + wheel_odom (ADR-0021)
│   │   ├── apro_interfaces/          # msg/srv 정의 (FollowerStatus·WaypointPath·PairTrigger…)
│   │   ├── apro_lift_align/          # 리프트 정렬 (LiDAR 기반) (ADR-0022)
│   │   ├── apro_localization/        # nav2_amcl + map_server + Cartographer SLAM (매핑용)
│   │   ├── apro_mqtt_bridge/         # VDA5050 MQTT ↔ ROS2 bridge (state·order·instantAction)
│   │   ├── apro_pair_sync/           # /pair/* 상시 채널 + Coupled Mode 상태머신 (ADR-0017)
│   │   ├── apro_scan_mask/           # 리프트 동작 시 LiDAR scan masking (ADR-0022)
│   │   ├── apro_teleop/              # 키보드/조이스틱 teleop (개발·디버깅)
│   │   └── apro_waypoint_follower/   # Pure Pursuit waypoint follower + 페어 추종 (ADR-0014~0019)
│   ├── README.md
│   └── SETUP.md                      # RPi5 + CAN 셋업 가이드
├── shared/                           # 언어 독립 계약
│   ├── vda5050/                      # order.schema.json 등 VDA5050 JSON 스키마
│   └── README.md
├── simulation/                       # Gazebo Garden 시뮬레이션 ws
│   ├── scripts/                      # generate_parking_world.py 등 시뮬 환경 셋업
│   ├── ws/src/apro_sim/              # spawn_pair.launch.py, world sdf, robot mesh
│   ├── README.md
│   └── SETUP.md
├── .dockerignore
├── .env.example                      # 로컬 dev 환경변수 템플릿
├── .env.prod.example                 # 운영 환경변수 템플릿
├── .gitattributes
├── .gitignore
├── docker-compose.override.yml.example   # 로컬 dev override 템플릿
├── docker-compose.yml                # postgres·redis·mosquitto·backend·frontend·nginx
├── Jenkinsfile                       # CI/CD pipeline
├── package-lock.json
└── README.md
```

## 사전 조건

| 컴포넌트 | 요구사항 |
|---|---|
| Frontend | Node.js 20+ (LTS), npm 또는 yarn |
| Backend | Python 3.11+, PostgreSQL 16 + TimescaleDB, Redis 7, Mosquitto MQTT |
| Robot | Ubuntu 24.04 Server + ROS2 Jazzy + nav2 (map_server·amcl·lifecycle_manager) + sllidar_ros2 + Cartographer |
| Firmware | STM32CubeIDE 1.13+ (NUCLEO-F446RE) |
| Infra (운영) | Docker 24+, docker compose v2, EC2 (Ubuntu 22.04+) |
| Simulation | Gazebo Garden + ROS2 Jazzy |

## 빌드 및 실행

### 1. 인프라 (docker-compose, 통합 dev 환경)

```bash
# 로컬 dev
cp docker-compose.override.yml.example docker-compose.override.yml
docker compose up -d

# 운영(EC2): override 없이 production compose 만
docker compose up -d
```

서비스: PostgreSQL (5432) · Redis (6379) · Mosquitto (1883) · backend (8000) · frontend (80) · nginx (443).

### 2. Backend (FastAPI)

```bash
cd backend/apro
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# DB 마이그레이션
alembic upgrade head
# dev 서버 (auto reload)
python run_dev.py
# 또는: uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

테스트: `pytest tests/`

### 3. Frontend (Vite + React)

```bash
cd frontend/apro
npm install
npm run dev      # 로컬 dev (http://localhost:5173)
npm run build    # 프로덕션 빌드 (dist/)
npm run lint
npm test
```

### 4. Robot (RPi5, ROS2 Jazzy)

```bash
cd robot
# 외부 vendor 패키지 (sllidar_ros2 등) 초기화
./scripts/setup_external_pkgs.sh
# 빌드
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
# 수동 실행 (leader)
ros2 launch apro_bringup robot_leader.launch.py
# 수동 실행 (follower)
ros2 launch apro_bringup robot_follower.launch.py
```

부팅 자동화는 아래 [RPi 부팅 자동화](#rpi-부팅-자동화-s14p31a109-306) 섹션 참조.

### 5. Firmware (STM32, NUCLEO-F446RE)

STM32CubeIDE 에서 `firmware/motor_rolling_clean/motor_rolling_clean.ioc` 열고 빌드 → ST-Link 로 NUCLEO 보드에 flash.

CAN 0x100 (cmd_velocity) · 0x110 (lift) · 0x120 (estop) · 0x200 (wheel omega feedback) · 0x210 (status) 프로토콜은 [`docs/robot/adr/0021-apro-can-protocol.md`](./docs/robot/adr/0021-apro-can-protocol.md) 참조.

### 6. Simulation (Gazebo)

```bash
cd simulation/ws
colcon build --symlink-install
source install/setup.bash
ros2 launch apro_sim spawn_pair.launch.py
```

자세한 셋업은 [`simulation/SETUP.md`](./simulation/SETUP.md) 참조.

## RPi 부팅 자동화 (S14P31A109-306)

각 RPi5 가 부팅하면 자동으로 can0 활성화 → ROS2 노드 일괄 launch 까지 진행되는 systemd 파이프라인.

```bash
# 각 RPi 에서 (workspace clone + 빌드 후)
cd ~/S14P31A109/robot
colcon build --symlink-install
sudo ./scripts/install_bringup.sh leader     # pi.local (robot1)
sudo ./scripts/install_bringup.sh follower   # pi2.local (robot2)
sudo reboot
# 확인
systemctl status apro-can-setup.service apro-robot.service
journalctl -u apro-robot.service -f
```

구성:
- `apro-can-setup.service` (oneshot, root) — can0 500kbps + txqueuelen 1000 설정
- `apro-robot.service` (user seonil) — `/etc/apro_role` 의 leader/follower 값으로 `ros2 launch apro_bringup robot_{role}.launch.py` 실행
- ROS_DOMAIN_ID=42 고정, Restart=on-failure

제거: `sudo ./scripts/uninstall_bringup.sh`

## 브랜치 전략

상세 규칙은 [`docs/git_convention.md`](./docs/git_convention.md) 참조. 요약:

| 브랜치 | 역할 |
|---|---|
| `master` | 최종 배포 브랜치. 안정성이 검증된 코드만 유지. **직접 커밋 금지** |
| `release` | 배포 준비 브랜치. `develop` 기준으로 생성, QA·통합 테스트 후 `master`로 병합 |
| `develop` | 개발 중 기능을 통합하는 브랜치. 모든 feat/fix 브랜치의 병합 대상 |
| `feat/[역할]-{티켓번호}-{기능}` | Epic 단위 기능 개발 브랜치. 완료 후 `develop`으로 병합 |
| `fix/[역할]-{티켓번호}-{기능}` | PR 리뷰 이후 수정 브랜치 |
| `hotfix/{기능 설명}` | 배포 후 긴급 오류 수정. `master`에서 분기 → `master`·`develop` 양쪽 병합 |
| `TIL` | 팀원별 학습 기록 전용 |

**역할 태그**: `BE` 백엔드 · `FE` 프론트엔드 · `HW` 하드웨어 · `FW` 펌웨어 · `ROBOT` 로봇 · `INFRA` 인프라

예: `feat/ROBOT-S14P31A109-105-경로수신`, `fix/FW-S14P31A109-104-DC모터제어`

## 커밋 컨벤션

```
[역할-티켓번호] 태그: 내용
```

> 브랜치는 Epic 기준이지만, 커밋 메시지에는 **Task 티켓 번호**를 사용한다.

예: `[BE-S14P31A109-115] feat: 로봇 위치 수신 API 구현`

| 태그 | 설명 |
|------|------|
| `feat` | 새로운 기능 추가 |
| `fix` | 버그 수정 |
| `docs` | 문서 수정 |
| `style` | 코드 포맷팅 등 로직 변경 없는 경우 |
| `refactor` | 코드 리팩토링 |
| `test` | 테스트 코드 추가 또는 수정 |
| `chore` | 빌드 설정, 패키지 매니저, 주석 추가 등 기타 작업 |
| `hw` | 회로도, BOM, 설계 파일 등 HW 전용 변경사항 |

## PR 컨벤션

PR 제목: `[역할/feat 또는 fix/Epic번호] 기능 설명` (예: `[BE/feat/101] 로봇 위치 수신 API 구현`). PR 본문 템플릿·체크리스트는 노션 페이지 내 컨벤션 참조.
