# apro 배포

GitLab push → Jenkins webhook → EC2 docker compose.

## 토폴로지

```
GitLab (s14-final/S14P31A109)
   │   push to develop
   ▼
Jenkins (EC2 호스트 systemd, prefix /jenkins)
   │   pipeline 5 stages
   ▼
EC2 ubuntu (54.180.235.229)
   ├─ apro-nginx     (TLS 종단, /api/* /ws/* /jenkins/ 프록시)
   ├─ apro-frontend  (nginx + 빌드된 SPA)
   ├─ apro-backend   (FastAPI + uvicorn)
   ├─ apro-postgres  (TimescaleDB)
   ├─ apro-redis
   └─ apro-mosquitto (MQTT broker)
```

도메인: `https://k14a109.p.ssafy.io` (Let's Encrypt, 2026-08-12 만료).

## Jenkins 파이프라인 ([`Jenkinsfile`](../Jenkinsfile))

5 stages:

1. **Checkout** — develop 체크아웃
2. **Backend Test** — pytest + coverage (게이트 50%). 실패 시 fail-fast
3. **Frontend Lint** — `npm run lint`. 실패 시 UNSTABLE (배포는 진행)
4. **Build & Deploy**
   - `/etc/apro/.env` → workspace `.env` 복사 (없으면 `.env.example` 폴백)
   - SSL cert 없으면 self-signed 자동 생성
   - `docker compose up -d --build --wait`
5. **Health Check** — `curl /health` 200 (5회 retry, 5초 간격)

빌드 timeout: 30분. 동시 빌드 금지 (`disableConcurrentBuilds`).

## 트리거

GitLab Settings → Webhooks:
- URL: `https://k14a109.p.ssafy.io/jenkins/project/apro-deploy`
- Trigger: Push events / All branches
- Secret token: 설정됨

수동: Jenkins UI → `apro-deploy` job → **Build Now**.

## 환경 변수

`/etc/apro/.env` (EC2 호스트, root:jenkins 0640):

```
# DB
POSTGRES_DB=apro
POSTGRES_USER=apro
POSTGRES_PASSWORD=apro1234
DATABASE_URL=postgresql+psycopg2://apro:apro1234@postgres:5432/apro
LOCATION_LOG_RETENTION_DAYS=30
STATUS_LOG_RETENTION_DAYS=90

# Redis
REDIS_URL=redis://redis:6379

# MQTT
MQTT_BROKER_HOST=mosquitto
MQTT_BROKER_PORT=1883
MQTT_USERNAME=
MQTT_PASSWORD=

# FastAPI
APP_ENV=production
DEBUG=false
SECRET_KEY=<64자 hex>
CORS_ORIGINS=https://k14a109.p.ssafy.io

# Admin
ADMIN_USERNAME=apro-admin
ADMIN_PASSWORD_HASH=$2b$12$...
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=1440

# Frontend
VITE_API_BASE_URL=
VITE_WS_BASE_URL=
```

비번 회전 절차: [OPERATIONS.md](OPERATIONS.md).

부팅 시 `validate_auth_config()` 가 production + ADMIN_PASSWORD_HASH 누락/포맷 오류면 즉시 RuntimeError → 컨테이너 부팅 실패 → 자동배포 fail.

## nginx ([`infra/nginx/conf.d/default.conf`](../infra/nginx/conf.d/default.conf))

- 80 → 443 redirect (Let's Encrypt webroot challenge `/well-known/acme-challenge/` 만 80 직접 서빙)
- 443: TLS 1.2/1.3, HSTS / CSP / X-Frame / Referrer-Policy 보안 헤더
- `/api/` → backend:8000 (WebSocket upgrade + rate limit 100r/m)
- `/jenkins/` → `host.docker.internal:8080/jenkins/` (호스트 Jenkins, INFRA-286)
  - `proxy_hide_header` 로 Jenkins 의 보안 헤더 중복 제거
- `/` → frontend:80 (SPA)

## systemd (`infra/systemd/`)

- `apro.service` — EC2 부팅 시 `docker compose up -d --wait` (1회)
- `apro-db-backup.{service,timer}` — 매일 03:00 KST DB 덤프 → `/var/backups/apro/` (INFRA-293)
- `apro-cert-renew.{service,timer}` — 매일 04:00 KST certbot renew + nginx reload

설치 절차: [`infra/systemd/README.md`](../infra/systemd/README.md). `apro.service` 만 현재 활성, 나머지는 INFRA-293 백로그.

## 첫 배포 후 검증

```bash
# 외부 health
curl -sI https://k14a109.p.ssafy.io/health
# HTTP/2 200 healthy

# 외부 로그인
curl -s -X POST https://k14a109.p.ssafy.io/api/v1/auth/login \
    -d "username=apro-admin&password=<비번>" \
    -w "\nHTTP %{http_code}\n"
# HTTP 200 + access_token
```

EC2 안 컨테이너:
```bash
sudo docker ps
# 6개 모두 healthy

sudo docker exec apro-backend env | grep -E "^(APP_ENV|ADMIN_USERNAME)"
# APP_ENV=production
# ADMIN_USERNAME=apro-admin
```

## 롤백

```bash
# 1) 옛 이미지로 재기동 (이전 build 가 docker layer 캐시에 남아 있을 때)
sudo docker tag apro-deploy-backend:latest apro-deploy-backend:rollback-candidate

# 2) git revert → push → 머지 → 자동배포 (정공법)
git revert <bad-commit>
git push origin develop

# 3) Jenkins UI 에서 옛 빌드 번호를 "Replay" — 가장 빠른 즉시 복구
```

## 외부 노출 / 차단 (UFW + AWS SG)

| 포트 | 외부 | 내부 (docker) | 용도 |
|---|---|---|---|
| 22 | 열림 | - | SSH |
| 80 | 열림 | nginx | HTTP → HTTPS redirect |
| 443 | 열림 | nginx | HTTPS |
| 8080 | **차단** | jenkins (host) | nginx 통해 /jenkins/ 로만 (INFRA-292) |
| 1883 | **차단** | mosquitto | 내부 / fake_robot 전용 |
| 5432 | **차단** | postgres | 내부 전용 |
| 6379 | **차단** | redis | 내부 전용 |

docker 가 publish 한 1883/5432/8080 은 UFW 우회 가능. 8080 은 `iptables DOCKER-USER` 룰로 차단됨 (INFRA-292 #3 메모).

## 관련 문서
- 자주 발생 문제 — [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- 운영자 액션 (비번 회전 / alembic 등) — [OPERATIONS.md](OPERATIONS.md)
