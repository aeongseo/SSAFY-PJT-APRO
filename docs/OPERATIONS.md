# apro 운영자 매뉴얼

EC2 운영 중 자주 쓰는 절차 모음. 시연 / 인계 / 사고 대응 시 참고.

> 향후 INFRA-295 (테스트·ALEMBIC 마감) 에서 API/MQTT/DATABASE/DEPLOYMENT/TROUBLESHOOTING 문서로 확장 예정. 본 파일은 운영 액션 위주.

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
