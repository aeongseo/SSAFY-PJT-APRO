# 자주 발생하는 문제 / 사고 대응

운영 중 발견한 함정 + 1차 디버깅 흐름.

---

## 1. 자동배포 실패 — backend 가 unhealthy

### 증상
- Jenkins Build & Deploy stage 에서 "dependency failed to start: container apro-backend is unhealthy"
- `docker ps` 에서 apro-backend 가 `health: starting` 후 unhealthy

### 1차 진단
```bash
ssh -i K14A109T.pem ubuntu@k14a109.p.ssafy.io
sudo docker logs --tail 80 apro-backend
```

### 흔한 원인
1. **`/etc/apro/.env` 설정 오류 — INFRA-295 validate_auth_config 가 부팅 차단**
   - 로그에 `ADMIN_PASSWORD_HASH 가 bcrypt 포맷이 아닙니다` 또는 `비어 있습니다`
   - 해결: [OPERATIONS.md](OPERATIONS.md) 의 ADMIN_PASSWORD 회전 절차로 .env 수정 → 재배포
2. **seed.py 에러** — 모델/seed 코드 불일치 (예: 미정의 상수)
   - 로그 끝부분 traceback 보면 명확
3. **DB 마이그레이션 미적용** — 코드에서 새 컬럼 참조하는데 DB 에 없음
   - 해결: `sudo docker exec apro-backend alembic upgrade head` ([OPERATIONS.md](OPERATIONS.md))

---

## 2. Jenkins 페이지 접속 실패 (`https://.../jenkins/` 502 / 타임아웃)

### 증상
- 브라우저에서 Jenkins URL 진입 시 502 / loading 멈춤
- nginx 로그에 `499` (client closed) 반복

### 원인 후보
1. **UFW 가 docker → host:8080 트래픽 차단** (INFRA-292 작업 중 발견)
   - 외부에서 8080 차단했더니 컨테이너 → 호스트 트래픽까지 막힘
   - 해결:
     ```bash
     sudo ufw allow from 172.16.0.0/12 to any port 8080 proto tcp comment 'jenkins via docker bridge'
     ```
2. **Jenkins prefix 미적용**
   - `curl -sI http://localhost:8080/jenkins/login` 가 200 안 나옴
   - 해결: `/etc/systemd/system/jenkins.service.d/override.conf` 에 `JENKINS_OPTS=--prefix=/jenkins` 확인 → `systemctl restart jenkins`
3. **nginx /jenkins/ location 누락**
   - `sudo docker exec apro-nginx grep -c "location /jenkins/" /etc/nginx/conf.d/default.conf` 가 0
   - 해결: 새 빌드 트리거해 conf 재배포 → `docker compose up -d --force-recreate nginx`

---

## 3. 어드민 로그인 401 ("ID 또는 비밀번호가 올바르지 않습니다")

### 1차 진단
```bash
# backend 가 production .env 를 읽고 있는지
sudo docker exec apro-backend env | grep -E "^(APP_ENV|ADMIN_USERNAME|ADMIN_PASSWORD_HASH)" \
    | sed 's/ADMIN_PASSWORD_HASH=.*/ADMIN_PASSWORD_HASH=<set>/'
```

### 흔한 원인
1. **.env 가 Jenkins user 권한으로 못 읽혀 fallback** (`APP_ENV=development` 가 보임)
   - 해결: `sudo chown root:jenkins /etc/apro/.env && sudo chmod 0640 /etc/apro/.env` 후 재배포
2. **자리표시자 그대로 저장** (`ADMIN_PASSWORD_HASH=<1)의 $2b$...>`)
   - INFRA-295 부팅 검증이 이걸 잡지만, dev 모드일 땐 그냥 통과되니 production 으로 두고 검증 활성화
3. **해시 만들 때 쓴 평문 ≠ 로그인 평문**
   - 해시는 단방향이라 확인 불가. 새로 만들어 .env 갱신 → force-recreate
4. **꺾쇠 그대로 입력** (`password=<apro1234>`)
   - curl 시 자리표시자 따라하면 실제 전송되는 비번이 `<apro1234>`. 빼고 다시.

---

## 4. WebSocket 연결 실패 (code 4401)

### 원인
- 어드민 토큰 없이 / 만료된 토큰으로 `/api/v1/ws/*` 접근
- INFRA-292 #2 가 query 파라미터 `?token=<jwt>` 검증

### 해결
- FE: 로그인 후 받은 토큰을 wsClient 가 자동 첨부 (`frontend/apro/src/lib/wsClient.ts`)
- 수동 디버깅: 브라우저 `chrome://net-internals/#sockets` 에서 ws URL 확인

---

## 5. HSTS 캐시로 인한 접근 불편

### 증상
- `http://k14a109.p.ssafy.io:8080/jenkins/` 같은 평문 URL 접근 시 브라우저가 강제 `https://` 로 업그레이드
- 시연 / 디버깅 중 평문이 잠시 필요할 때 차단됨

### 해결
- 시크릿 모드 새 탭 (HSTS 캐시 분리)
- 또는 SSH 터널 + localhost 우회:
  ```bash
  ssh -i K14A109T.pem -L 18080:localhost:8080 ubuntu@k14a109.p.ssafy.io
  # 브라우저: http://localhost:18080/jenkins/
  ```
- Chrome HSTS 캐시 일시 삭제: `chrome://net-internals/#hsts` → "Delete domain security policies"

---

## 6. bcrypt 4.x 호환성 (passlib 1.7.4)

### 증상
- 로그인 시도 시 `ValueError: password cannot be longer than 72 bytes`
- 또는 import 시 `AttributeError: module 'bcrypt' has no attribute '__about__'`

### 원인
- passlib 1.7.4 의 `detect_wrap_bug` 가 72바이트 초과 internal test secret 사용 → bcrypt 4.x 가 silent truncate 안 함
- INFRA-289 hotfix 로 `bcrypt==3.2.2` 핀

### 해결
- `backend/apro/requirements.txt` 에서 `bcrypt==3.2.2` 유지
- 새 마이그레이션 시 본인 PC 에서 해시 생성 명령도 `bcrypt==3.2.2` 명시:
  ```bash
  pip install 'passlib[bcrypt]==1.7.4' 'bcrypt==3.2.2'
  ```

---

## 7. pytest 실패 — JWT 변조 테스트 flaky

### 증상
- `test_decode_token_rejects_tampered` / `test_require_admin_401_on_tampered_signature` / `test_me_with_tampered_token_returns_401` 가 가끔 fail

### 원인
- 토큰 마지막 글자 `A↔B` 토글이 base64url 의 패딩 비트만 바꾸는 경우 시그니처 바이트 동일 → "tampered" 가 정상 토큰으로 통과
- INFRA-295 에서 잘못된 키로 재서명하는 방식으로 결정성 확보 완료

### 재발 시
- 새 변조 테스트 추가할 때 동일 함정 주의 — 항상 다른 키로 재서명하거나 payload 변조 후 원래 키로 서명

---

## 8. 컨테이너 재기동 후 상태 잃음

### 증상
- `docker compose down -v` 또는 volume 명시 삭제 후 postgres 데이터 사라짐

### 명세
- 의도된 동작 — `down -v` 는 named volume 까지 삭제
- 데이터 보존하려면 `down --remove-orphans` (volume 안 건드림)

### 복구
- 백업이 있으면 [OPERATIONS.md](OPERATIONS.md) 의 DB 백업 복원 절차
- 없으면 seed 만 다시 채워 시연 가능 상태로 복귀 (실 데이터는 손실)

---

## 9. EC2 가 자기 public 도메인 self-call 실패

### 증상
- EC2 안에서 `curl https://k14a109.p.ssafy.io/...` timeout 또는 SSL 오류
- Jenkins "역방향 프록시 잘못 설정" 경고 등

### 원인
- AWS NAT hairpin 동작 불일치 / DNS 해석 후 자기 public IP 로 outbound 안 됨

### 해결 (필요 시)
- `/etc/hosts` 에 자기 자신을 localhost 매핑:
  ```bash
  echo "127.0.0.1 k14a109.p.ssafy.io" | sudo tee -a /etc/hosts
  ```
- self-call 만 영향 받음 — 외부 사용자에겐 무영향

---

## 10. systemd apro.service 적용 안 됨

### 증상
- EC2 재부팅 후 컨테이너 자동 기동 안 됨

### 진단
```bash
sudo systemctl status apro.service
# Loaded: ... enabled?
```

### 해결
```bash
sudo systemctl enable apro.service
# 다음 부팅부터 자동
```

설치 절차 전체: [`infra/systemd/README.md`](../infra/systemd/README.md)

---

## 더 깊은 진단이 필요할 때

- backend 컨테이너 로그: `sudo docker logs --tail 200 apro-backend`
- nginx 접근 로그: `sudo docker logs --tail 100 apro-nginx`
- correlation ID 로 한 요청의 모든 로그 추적: 응답 헤더 `X-Request-ID` 값 grep
- Jenkins 빌드 로그: `/var/lib/jenkins/jobs/apro-deploy/builds/<#>/log`
