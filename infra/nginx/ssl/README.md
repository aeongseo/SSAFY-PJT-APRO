# nginx TLS 인증서 관리 (INFRA-276)

운영 EC2 (`k14a109.p.ssafy.io`) 는 Let's Encrypt 를, 로컬 dev 는 self-signed
인증서를 사용한다. `infra/nginx/conf.d/default.conf` 가 두 경우 모두 다음
경로를 읽으므로 운영자는 그 경로에 파일만 채워두면 된다:

```
infra/nginx/ssl/fullchain.pem   — 인증서 (cert + 중간 체인)
infra/nginx/ssl/privkey.pem     — 개인키
```

두 파일 모두 `.gitignore` 되어 있어 절대 git 에 commit 되지 않는다.

## 로컬 dev — self-signed

```bash
bash infra/nginx/ssl/generate-self-signed.sh
docker compose up -d --build nginx
```

브라우저로 `https://localhost/` 접속 시 경고가 뜨면 "고급 → 진행" 클릭.

## 운영 EC2 — Let's Encrypt (HTTP-01 challenge)

### 사전 준비
- UFW 80/443 허용:
  ```bash
  sudo ufw allow 80
  sudo ufw allow 443
  ```
- 도메인 (`k14a109.p.ssafy.io`) 이 EC2 IP 로 향하도록 SSAFY 측에 확인 완료
- nginx 가 80 으로 받을 수 있는 상태에서 절차 진행 (`apro-nginx` 컨테이너 가동 중)

### 발급 (최초 1회)

certbot 컨테이너로 webroot challenge 사용. nginx 의 `/.well-known/acme-challenge/`
가 `/var/www/certbot` 으로 매핑되므로 해당 경로를 공유한다.

```bash
# 1. nginx 가 80 으로 받을 수 있는 상태에서 (HTTPS 라인은 임시로 주석 처리하거나
#    self-signed 더미라도 두고) 발급 시도.

# 2. certbot 발급
docker run --rm \
    -v "$(pwd)/infra/nginx/ssl:/etc/letsencrypt" \
    -v "/var/www/certbot:/var/www/certbot" \
    certbot/certbot:latest \
    certonly --webroot \
    -w /var/www/certbot \
    -d k14a109.p.ssafy.io \
    --email <운영자_이메일> \
    --agree-tos --no-eff-email

# 3. 발급된 파일을 nginx 가 읽는 경로로 복사 (또는 symlink).
sudo cp infra/nginx/ssl/live/k14a109.p.ssafy.io/fullchain.pem infra/nginx/ssl/fullchain.pem
sudo cp infra/nginx/ssl/live/k14a109.p.ssafy.io/privkey.pem   infra/nginx/ssl/privkey.pem

# 4. nginx 재시작
docker compose restart nginx
```

### 자동 갱신 (90일 만료 전)

운영 자동화 (INFRA-277 systemd timer) 에서 다음 명령을 매일 1회 실행하도록 등록:

```bash
docker run --rm \
    -v "$(pwd)/infra/nginx/ssl:/etc/letsencrypt" \
    -v "/var/www/certbot:/var/www/certbot" \
    certbot/certbot:latest renew --webroot -w /var/www/certbot

# 갱신 발생 시 nginx reload (변경 없으면 no-op).
docker compose exec nginx nginx -s reload
```

### 트러블슈팅

| 증상 | 원인 / 해결 |
|---|---|
| `Connection refused` to port 80 | UFW 차단 — `sudo ufw allow 80` |
| `DNS problem: NXDOMAIN` | 도메인이 EC2 IP 로 안 향함 — SSAFY 측 확인 |
| `Too many requests` | Let's Encrypt rate limit (도메인당 주 50회). 며칠 후 재시도 |
| 갱신 후 브라우저가 옛 인증서 캐싱 | 브라우저 캐시 비우거나 nginx 재시작 |
