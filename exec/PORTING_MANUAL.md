# 포팅 매뉴얼 — S14P31A109 스마트 주차 플랫폼 (APRO)

GitLab `develop` 브랜치 클론 이후 빌드 및 배포까지의 모든 절차.

---

## 1. 사용 제품·도구·버전

### 1.1 IDE / 개발 환경

| 구분 | 제품 | 버전 |
|---|---|---|
| Backend IDE | PyCharm Professional 또는 VSCode | 2024.x (권장) |
| Frontend IDE | VSCode | 1.94+ |
| Firmware IDE | STM32CubeIDE | 1.13+ |
| Robot IDE | VSCode + ROS extension | 1.94+ |

### 1.2 런타임·언어·프레임워크

| 컴포넌트 | 런타임 | 버전 |
|---|---|---|
| Backend | Python | 3.11+ |
| Backend WAS | uvicorn (FastAPI 0.136.0) | requirements.txt 기준 |
| Frontend | Node.js | 20 LTS (권장 20.18+) |
| Frontend 빌드 | Vite | 6.x |
| Frontend Framework | React | 19.2.5 |
| Frontend UI | MUI (Material-UI) | 9.0.0 |
| Frontend 데이터 | TanStack Query / Table | 5.100.9 / 8.21.3 |
| Robot OS | Ubuntu Server | 24.04 LTS (RPi5 64bit) |
| Robot Middleware | ROS2 | Jazzy Jalisco |
| Robot Localization | nav2 (map_server, amcl, lifecycle_manager) | Jazzy 표준 |
| Robot SLAM | Cartographer (매핑용) | Jazzy 표준 |
| Robot LiDAR | sllidar_ros2 (RPLiDAR C1) | latest |
| Firmware | STM32 HAL (FreeRTOS **미사용**, HAL tick polling) | F4 v1.27.x |
| Firmware Board | NUCLEO-F446RE | — |
| Container | Docker / docker compose | 24+ / v2 |
| Web Server | nginx (alpine) | 1.27+ |
| DB | PostgreSQL + TimescaleDB | `timescale/timescaledb-ha:pg16` |
| Cache | Redis | 7-alpine |
| MQTT Broker | Eclipse Mosquitto | 2.x |
| CI/CD | Jenkins | declarative pipeline |
| OS (운영 서버) | Ubuntu | 22.04+ (AWS EC2) |

### 1.3 주요 설정값

| 항목 | 값 | 비고 |
|---|---|---|
| Backend 포트 | 8000 (내부) | nginx reverse proxy |
| Frontend 포트 | 80 (컨테이너 내부) | nginx serve |
| nginx HTTP/HTTPS | 80 / 443 | EC2 노출 |
| MQTT TCP / TLS | 1883 / 8883 | EC2 노출 |
| PostgreSQL | 5432 | 내부, dev override 시 호스트 노출 |
| Redis | 6379 | 내부 |
| ROS_DOMAIN_ID | 42 | leader/follower 동일 |
| RMW_IMPLEMENTATION | rmw_fastrtps_cpp | 고정 |
| CAN bitrate | 500 kbps | RPi5 ↔ NUCLEO |
| 도메인 | k14a109.p.ssafy.io | SSAFY 운영 |

---

## 2. 환경 변수

### 2.1 환경 파일 위치

| 환경 | 파일 경로 | 비고 |
|---|---|---|
| 로컬 dev | `S14P31A109/.env` | `.env.example` 복사 후 채움 |
| 운영 (EC2) | `/etc/apro/.env` | Jenkinsfile 의 `ENV_FILE_SOURCE` 가 우선 참조 |
| 운영 권한 | `chown root:docker` + `chmod 0640` | 권장 |

### 2.2 변수 전체 목록 (`.env.example` 기준)

```
# ==================== Database ====================
POSTGRES_DB=apro
POSTGRES_USER=apro
POSTGRES_PASSWORD=apro1234              # 운영: openssl rand -base64 24
DATABASE_URL=postgresql+psycopg2://apro:apro1234@postgres:5432/apro
LOCATION_LOG_RETENTION_DAYS=30
STATUS_LOG_RETENTION_DAYS=90

# ==================== Redis ====================
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_URL=redis://redis:6379

# ==================== MQTT (Mosquitto) ====================
MQTT_BROKER_HOST=mosquitto
MQTT_BROKER_PORT=1883
MQTT_USERNAME=                          # 운영: apro-backend
MQTT_PASSWORD=                          # 운영: CHANGE_ME

# ==================== FastAPI ====================
APP_ENV=development                     # 운영: production
DEBUG=true                              # 운영: false
SECRET_KEY=change-this-in-production    # 운영: openssl rand -hex 32
CORS_ORIGINS=http://localhost:5173      # 운영: https://k14a109.p.ssafy.io

# ==================== Admin Auth (JWT) ====================
ADMIN_USERNAME=admin
ADMIN_PASSWORD_HASH=                    # 운영 필수. bcrypt 해시
ADMIN_PASSWORD=admin                    # dev only fallback
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=1440

# ==================== Frontend build args ====================
VITE_API_BASE_URL=                      # 동일 origin 이면 빈 값 유지
VITE_WS_BASE_URL=
```

### 2.3 ADMIN_PASSWORD_HASH 생성 방법

```bash
python -c "from passlib.context import CryptContext; print(CryptContext(schemes=['bcrypt']).hash('실제비번'))"
# 출력 ($2b$12$... 로 시작) 을 .env 에 그대로 붙여넣기
```

### 2.4 Robot RPi 환경 변수

`/etc/systemd/system/apro-robot.service` 에 정의 (install_bringup.sh 가 설치):

```
ROS_DOMAIN_ID=42
RMW_IMPLEMENTATION=rmw_fastrtps_cpp
```

`/etc/apro_role` — leader 또는 follower (install_bringup.sh 가 기록).

---

## 3. 빌드 및 배포

### 3.1 로컬 dev (docker compose)

```bash
# 1) 클론
git clone https://lab.ssafy.com/s14-final/S14P31A109.git
cd S14P31A109

# 2) 환경 파일
cp .env.example .env
cp docker-compose.override.yml.example docker-compose.override.yml

# 3) 컨테이너 빌드 + 기동
docker compose up -d --build

# 4) DB 초기 데이터 (선택)
docker compose exec -T postgres psql -U apro -d apro < exec/initial_dump.sql

# 5) 확인
docker compose ps          # 모든 서비스 healthy 인지
curl http://localhost:8000/health
```

### 3.2 운영 EC2 배포 (Jenkins CI/CD)

Jenkinsfile 파이프라인 (declarative):
1. **Checkout** — GitLab develop 클론
2. **Backend Test** — pytest (커버리지 50% 락다운, 실패 시 빌드 중단)
3. **Frontend Lint** — npm run lint (실패는 unstable, 빌드 계속)
4. **Build & Deploy** — `docker compose up -d --build`
5. **Health Check** — `/health` 200 OK 대기

운영 사전 준비 (EC2):
```bash
# 1) /etc/apro/.env 작성 (.env.prod.example 참고)
sudo mkdir -p /etc/apro
sudo cp .env.prod.example /etc/apro/.env
sudo vim /etc/apro/.env           # CHANGE_ME 모두 채움
sudo chown root:docker /etc/apro/.env
sudo chmod 0640 /etc/apro/.env

# 2) certbot webroot
sudo mkdir -p /var/www/certbot

# 3) UFW 포트 허용
sudo ufw allow 22 80 443 8883/tcp

# 4) systemd unit (선택)
sudo cp infra/systemd/apro.service /etc/systemd/system/
sudo cp infra/systemd/apro-cert-renew.{service,timer} /etc/systemd/system/
sudo cp infra/systemd/apro-db-backup.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now apro.service apro-cert-renew.timer apro-db-backup.timer
```

GitLab push (develop) → Jenkins webhook → 자동 배포.

### 3.3 Frontend 단독 빌드 (CI 외부)

```bash
cd frontend/apro
npm install
npm run build       # dist/ 생성
npm test            # vitest
npm run lint
```

### 3.4 Backend 단독 빌드 / dev 실행

```bash
cd backend/apro
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
alembic upgrade head                   # 마이그레이션
python run_dev.py                      # 또는 uvicorn main:app --reload --port 8000
pytest tests/ -v                       # 테스트
```

### 3.5 Robot (RPi5) 배포

```bash
# 각 RPi (pi.local, pi2.local) 에서
git clone https://lab.ssafy.com/s14-final/S14P31A109.git ~/S14P31A109
cd ~/S14P31A109/robot
./scripts/setup_external_pkgs.sh       # sllidar_ros2 등 vendor
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install

# 부팅 자동화 설치 (S14P31A109-306)
sudo ./scripts/install_bringup.sh leader      # pi 에서
sudo ./scripts/install_bringup.sh follower    # pi2 에서
sudo reboot

# 확인
systemctl status apro-can-setup.service apro-robot.service
journalctl -u apro-robot.service -f
```

### 3.6 Firmware (STM32) 배포

1. STM32CubeIDE 에서 `firmware/motor_rolling_clean/motor_rolling_clean.ioc` 열기
2. Project → Build (Ctrl+B)
3. NUCLEO-F446RE ST-Link 연결
4. Run → Run As → STM32 C/C++ Application

펌웨어 변경 없이 재사용 시 `.elf` 또는 `.bin` 만 flash.

---

## 4. 배포 시 특이사항

### 4.1 서비스 의존성 순서 (docker compose)

- `postgres` healthcheck 통과 → `backend` 부팅 (init_db + seed + graph build 30~60초)
- `backend` healthcheck 통과 → `nginx` 부팅 (upstream resolve 실패 회피)
- `mosquitto` 는 healthcheck 없으나 `backend` 가 lazy 재연결로 흡수

### 4.2 운영 보안

- 운영 `.env` 는 git 추적 금지 (`.gitignore` 등재). `/etc/apro/.env` 호스트 격리.
- ADMIN_PASSWORD_HASH 비어 있고 APP_ENV=production 이면 첫 로그인 시 RuntimeError. 반드시 bcrypt 해시 등록.
- mosquitto 운영은 `infra/mosquitto/config/passwd` 사용. dev 는 anonymous.

### 4.3 TLS / Let's Encrypt

- nginx `/var/www/certbot` HTTP-01 challenge webroot 사용
- `apro-cert-renew.timer` 가 주기적 갱신

### 4.4 RPi 부팅 자동화

- can0 인터페이스는 root 권한 필요 → `apro-can-setup.service` (oneshot) 가 ip link 처리
- `apro-robot.service` 는 `/etc/apro_role` (leader/follower) 로 launch 자동 선택
- ROS_DOMAIN_ID=42 두 RPi 동일 — 다르면 토픽 통신 불가

### 4.5 시뮬레이션 (Gazebo)

```bash
cd simulation/ws
colcon build --symlink-install
source install/setup.bash
ros2 launch apro_sim spawn_pair.launch.py
```

상세는 `simulation/SETUP.md` 참조.

### 4.6 알려진 함정

- RPi reboot 후 follower 가 움직이지 않으면 `~/.bashrc` 의 `ROS_DOMAIN_ID=42` 영구 설정 확인
- 메카넘 휠 장착 방향 (롤러 X) 잘못되면 a/d 누를 때 제자리 회전 대신 다른 거동
- LiDAR `/dev/ttyUSB0` permission denied → seonil 이 `dialout` 그룹 가입 필요 (install_bringup.sh 가 자동 처리)

---

## 5. DB 접속 정보 / 주요 프로퍼티 파일 목록

### 5.1 DB 접속 정보

| 환경 | 호스트 | 포트 | DB 명 | 사용자 | 비밀번호 |
|---|---|---|---|---|---|
| 로컬 dev | `postgres` (컨테이너 hostname) 또는 `localhost` (override 시) | 5432 | `apro` | `apro` | `apro1234` |
| 운영 | `postgres` (컨테이너 hostname) | 5432 | `apro` | `apro` | `.env` 의 `POSTGRES_PASSWORD` |

접속 URL 형식:
```
postgresql+psycopg2://apro:<PASSWORD>@postgres:5432/apro
```

### 5.2 ERD / 마이그레이션

- ERD 및 테이블 스키마: `docs/DATABASE.md`
- 마이그레이션 파일: `backend/apro/alembic/versions/`
- 적용 명령: `alembic upgrade head`

### 5.3 주요 계정 / 프로퍼티 파일 목록

| 파일 | 역할 |
|---|---|
| `.env` (로컬) / `/etc/apro/.env` (운영) | DB·Redis·MQTT·JWT·Admin·CORS 일체 |
| `.env.example` | 로컬 dev 템플릿 |
| `.env.prod.example` | 운영 템플릿 (CHANGE_ME 표시) |
| `backend/apro/alembic.ini` | Alembic 설정 (DB URL 은 `.env` 에서 주입) |
| `backend/apro/requirements.txt` | 운영 의존성 |
| `backend/apro/requirements-dev.txt` | 테스트·lint 의존성 |
| `frontend/apro/package.json` | Frontend 의존성 + 빌드 스크립트 |
| `docker-compose.yml` | 운영 base compose |
| `docker-compose.override.yml.example` | 로컬 dev override (호스트 포트 노출) |
| `Jenkinsfile` | CI/CD 파이프라인 정의 |
| `infra/nginx/conf.d/` | nginx 라우팅 설정 |
| `infra/mosquitto/config/` | MQTT 브로커·ACL·TLS |
| `infra/systemd/` | EC2 호스트 systemd unit (apro·cert-renew·db-backup) |
| `robot/scripts/systemd/` | RPi systemd unit (apro-can-setup·apro-robot) |
| `/etc/apro_role` | RPi 역할 식별 (leader / follower) |
| `exec/initial_dump.sql` | 초기 DB 시드 (시연용) |

### 5.4 어드민 계정 (시연용)

| 항목 | 값 |
|---|---|
| URL | `https://k14a109.p.ssafy.io/admin` |
| 사용자명 | `.env` 의 `ADMIN_USERNAME` (dev 기본 `admin`) |
| 비밀번호 | `.env` 의 `ADMIN_PASSWORD` (dev 기본 `admin`) / 운영은 bcrypt 해시 |
| JWT 만료 | 24시간 |
