# infra

AWS EC2 배포용 설정 파일 모음.

- `nginx/` — 리버스 프록시 설정, Let's Encrypt TLS, 정적 서빙.
- `mosquitto/` — MQTT 브로커 설정, ACL, TLS(8883).
- `systemd/` — FastAPI 백엔드, Mosquitto 서비스 유닛.

UFW 허용 포트: 22, 80, 443, 8883.


# Infra

## 개요
현대 위아 자동 주차 로봇 시스템(`apro`)의 Docker Compose 기반 인프라 구성입니다.

## 주요 서비스
| 서비스       | 역할                          | 포트          |
|-------------|-------------------------------|---------------|
| postgres    | TimescaleDB (주차 기록, 위치 로그) | 5432         |
| redis       | 캐싱, Celery 브로커           | 6379         |
| mosquitto   | MQTT Broker                   | 1883, 8883   |
| backend     | FastAPI (REST API)            | 8000         |
| nginx       | Reverse Proxy + HTTPS         | 80, 443      |

## Docker Compose 실행 방법

```
cd ~/S14P31A109

# 1. 환경변수 파일 생성 (최초 1회)
cp .env.example .env

# 2. 빌드 및 실행
docker compose up -d --build

# 3. 상태 확인
docker compose ps

# 4. 로그 확인 (문제 발생 시)
docker compose logs -f backend
```
주요 명령어

중지: docker compose down
전체 재빌드: docker compose up -d --build --force-recreate
로그 전체 보기: docker compose logs -f

Jenkins Pipeline

GitLab push 시 자동으로 docker compose up -d --build 실행

디렉토리 구조
```
infra/
├── nginx/
│   └── conf.d/
│       └── default.conf
├── mosquitto/
│   └── config/
│       └── mosquitto.conf
└── README.md
```