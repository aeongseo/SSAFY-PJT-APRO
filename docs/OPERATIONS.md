# apro 운영자 매뉴얼

EC2 운영 중 자주 쓰는 절차 모음. 시연 / 인계 / 사고 대응 시 참고.

## 관련 문서

- [API.md](API.md) — REST 엔드포인트 색인 + 권한 모델 + 응답 스키마
- [DEPLOYMENT.md](DEPLOYMENT.md) — Jenkins 파이프라인 + .env + nginx + systemd
- [DATABASE.md](DATABASE.md) — 테이블 / hypertable / 마이그레이션
- [MQTT.md](MQTT.md) — VDA5050 토픽 + 페이로드
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — 자주 발생하는 문제 / 사고 대응

---

## ADMIN_PASSWORD 회전

어드민 로그인 비번 노출 / 유출 의심 / 정기 교체 시.

### 1) 본인 PC 에서 새 비번의 bcrypt 해시 생성

```bash
docker run --rm python:3.11-slim sh -c \
  "pip install -q 'passlib[bcrypt]==1.7.4' 'bcrypt==3.2.2' && \
   python -c 'from passlib.context import CryptContext; print(CryptContext(schemes=[\"bcrypt\"]).hash(\"새비번여기\"))'"
```

출력 (`$2b$12$...` 약 60자) 통째로 복사. 비번은 따옴표 안에만 실제 값으로 교체.

### 2) EC2 `/etc/apro/.env` 갱신

```bash
ssh -i K14A109T.pem ubuntu@k14a109.p.ssafy.io
sudo nano /etc/apro/.env
```

`ADMIN_PASSWORD_HASH=` 줄을 1) 의 새 해시로 교체. 저장 (Ctrl+O → Enter → Ctrl+X).

```bash
# 권한 유지 확인 (root:jenkins 0640)
ls -la /etc/apro/.env
```

### 3) backend 재기동

```bash
cd /var/lib/jenkins/workspace/apro-deploy
sudo cp /etc/apro/.env .env
sudo docker compose up -d --force-recreate backend
sleep 20
sudo docker exec apro-backend env | grep ADMIN_USERNAME
# ADMIN_USERNAME=apro-admin (확인용)
```

### 4) 새 비번으로 로그인 검증

본인 PC 에서:
```bash
curl -s -X POST https://k14a109.p.ssafy.io/api/v1/auth/login \
  -d "username=apro-admin&password=새비번여기" \
  -w "\nHTTP %{http_code}\n"
# HTTP 200 + access_token 응답 → 성공
```

### 롤백 (해시가 잘못된 경우)

옛 해시 값을 알고 있으면 그대로 되돌려 2~3 단계 재실행. 모르면 새 비번 다시 정해 1~4 처음부터.

---

## (백로그) DB 비번 회전

현재 `apro1234` 유지. 외부 5432 차단 상태 (`AWS SG + docker bridge`) 라 외부 위협 0. 운영 인계 또는 SG 변경 시 회전 필요. 절차는 추후 백로그 티켓.

핵심 메모:
- `/etc/apro/.env` 의 `POSTGRES_PASSWORD` 와 `DATABASE_URL` 둘 다 갱신
- `ALTER USER apro WITH PASSWORD '<신규>';` 를 컨테이너 내 psql 로 직접 실행 (env 변경만으로는 DB 비번 안 바뀜)
- backend force-recreate
- 옛 backup 파일에서 복원 시 옛 비번 사용한 경우 충돌

---

## (백로그) mosquitto 인증 + TLS 활성화

현재 `allow_anonymous true` + 1883 외부 차단 상태. firmware 측 username/password 합의 후 활성화 예정. 절차는 `infra/mosquitto/config/README.md` 참조.

---

## 데이터베이스 마이그레이션 (alembic)

ORM 모델 (`backend/apro/models/*.py`) 변경 시 alembic 으로 DB 스키마를 동기화한다.

### 현재 동작 (INFRA-277)

`backend/apro/database.py:init_db()` 의 부팅 흐름:

1. `Base.metadata.create_all()` — ORM 모델 → 테이블 직접 생성 (fresh DB 대응)
2. `_stamp_alembic_head_if_empty()` — `alembic_version` 이 비어 있으면 현재 head 로 stamp

즉 **부팅 자체가 새 마이그레이션을 자동 적용하지는 않는다**. 이미 존재하는 테이블에 ORM 모델만 바뀌면 새 컬럼이 안 만들어진다 — 운영자가 명시적으로 `alembic upgrade head` 를 돌려야 반영.

> 의도된 설계: 위험한 마이그레이션 (테이블 drop / 컬럼 rename) 이 자동 실행되어 운영 데이터가 손상되는 사고를 막기 위함. 운영 인계 후 자동 적용으로 전환하려면 별도 백로그.

### 새 마이그레이션 추가 (개발자)

1. 모델 변경 — `backend/apro/models/<...>.py` 에 컬럼 추가 / 인덱스 추가 등
2. 본인 PC 에서 revision 생성:
   ```bash
   cd backend/apro
   MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD:/app" -w /app \
       --network host \
       -e DATABASE_URL=postgresql+psycopg2://apro:apro1234@localhost:5432/apro \
       python:3.11-slim sh -c \
       "apt-get update -qq && apt-get install -y -qq gcc libpq-dev > /dev/null \
        && pip install --no-cache-dir -q -r requirements.txt \
        && alembic revision --autogenerate -m '<설명>'"
   ```
3. `backend/apro/alembic/versions/<rev>_<설명>.py` 가 생성됨 → **반드시 사람 눈으로 검토** (autogenerate 가 항상 정답은 아님)
4. 위험 패턴 확인:
   - `op.drop_table(...)` / `op.drop_column(...)` — 데이터 손실
   - `op.alter_column(..., type_=...)` — 큰 테이블에서 lock 가능
   - `op.rename_column(...)` — autogenerate 는 보통 drop+add 로 만듦 → 데이터 손실
   - 위 경우 수동으로 데이터 보존 SQL 추가하거나 nullable=True 로 컬럼 추가 → 백필 → not null 전환의 2단계 분리
5. 커밋 + push + MR → develop 머지

### 운영 적용 (EC2)

자동 배포 → 컨테이너 새 코드로 재기동 후, 운영자가 수동으로 마이그레이션 실행:

```bash
ssh -i K14A109T.pem ubuntu@k14a109.p.ssafy.io

# 1) 적용 전 DB 백업 (안전망)
cd /var/lib/jenkins/workspace/apro-deploy
sudo docker exec apro-postgres pg_dump -U apro -d apro \
    > ~/db-backup-before-migration-$(date +%Y%m%d-%H%M).sql
ls -lh ~/db-backup-before-migration-*.sql

# 2) 현재 상태 확인
sudo docker exec apro-backend alembic current
# 출력: <head_rev> (head) — 이미 최신
# 또는: <old_rev> — 마이그레이션 대기 중

# 3) 마이그레이션 적용
sudo docker exec apro-backend alembic upgrade head

# 4) 적용 후 상태 재확인
sudo docker exec apro-backend alembic current
# <new_head_rev> (head) 로 변경되어야 함

# 5) health check
curl -sI https://k14a109.p.ssafy.io/health
# HTTP 200 healthy
```

### 롤백

문제 발생 시:

```bash
# 한 단계만 되돌리기
sudo docker exec apro-backend alembic downgrade -1

# 특정 리비전으로
sudo docker exec apro-backend alembic downgrade <old_rev>

# 마이그레이션 파일 자체에 데이터 손상 시 — pg_dump 복원
cat ~/db-backup-before-migration-YYYYMMDD-HHMM.sql | \
    sudo docker exec -i apro-postgres psql -U apro -d apro
```

### 주의사항

- **fresh DB 첫 부팅** 은 `create_all() + stamp head` 로 처리됨 → `alembic upgrade head` 불필요
- **기존 DB + 새 마이그레이션** 만 `alembic upgrade head` 가 필요
- `alembic upgrade head` 가 동일 마이그레이션을 두 번 적용하지 않으므로 멱등 — 의심되면 재실행해도 안전
- 큰 테이블에 ALTER COLUMN 등은 lock 유발 → 시연 직전엔 피할 것
