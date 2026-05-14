# systemd 운영 자동화 (INFRA-277)

EC2 재부팅 후 docker-compose 스택 자동 기동, postgres 백업 야간 1회, Let's
Encrypt 인증서 자동 갱신을 systemd unit 으로 등록한다. 모두 oneshot/timer 패턴.

## 구성

| 파일 | 역할 |
|---|---|
| `apro.service` | EC2 부팅 시 `docker compose up -d --wait` 1회 실행 |
| `apro-db-backup.service` + `.timer` | 매일 03:00 KST postgres 덤프 → `/var/backups/apro/` |
| `apro-cert-renew.service` + `.timer` | 매일 04:00 KST certbot renew + nginx reload |

`docker compose` 자체의 `restart: unless-stopped` 정책이 컨테이너 단위 재기동
을 책임지고, systemd 는 "호스트 재부팅 후 한 번 띄우기" + "주기 작업 트리거"
만 담당한다.

## 설치 절차 (EC2 SSH)

```bash
cd /var/lib/jenkins/workspace/apro-deploy

# 1) unit 파일 설치
sudo cp infra/systemd/apro.service               /etc/systemd/system/
sudo cp infra/systemd/apro-db-backup.service     /etc/systemd/system/
sudo cp infra/systemd/apro-db-backup.timer       /etc/systemd/system/
sudo cp infra/systemd/apro-cert-renew.service    /etc/systemd/system/
sudo cp infra/systemd/apro-cert-renew.timer      /etc/systemd/system/
sudo systemctl daemon-reload

# 2) 백업 디렉토리 + webroot 사전 생성
sudo mkdir -p /var/backups/apro /var/www/certbot

# 3) DB 백업 스크립트 실행 권한
sudo chmod +x /var/lib/jenkins/workspace/apro-deploy/infra/scripts/db-backup.sh

# 4) 부팅 자동 기동 + timer 활성화
sudo systemctl enable --now apro.service
sudo systemctl enable --now apro-db-backup.timer
sudo systemctl enable --now apro-cert-renew.timer
```

## 동작 확인

```bash
# 부팅 service 상태 (active, RemainAfterExit=yes 라 "exited" 가 정상)
sudo systemctl status apro.service

# timer 등록 확인 + 다음 실행 시각
sudo systemctl list-timers | grep apro

# 백업 수동 실행 (timer 기다리지 않고)
sudo systemctl start apro-db-backup.service
sudo journalctl -u apro-db-backup.service -n 30

# 백업 결과 확인
ls -lah /var/backups/apro/
```

## 갱신 / 변경

unit 파일을 수정한 뒤:
```bash
sudo cp infra/systemd/<수정한 파일> /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl restart <서비스명>
```

unit 파일을 git 으로 가져오는 게 정석. EC2 의 `/etc/systemd/system/` 에 있는
파일을 직접 수정하지 말 것 (다음 배포 시 덮어쓰기 누락 위험).

## 트러블슈팅

| 증상 | 원인 / 해결 |
|---|---|
| `apro.service` start 시 timeout | `--wait` 가 healthcheck 통과 대기. `docker compose ps` 로 어떤 컨테이너가 unhealthy 인지 확인 |
| `apro-db-backup.service` 실패 — `apro-postgres: No such container` | apro.service 가 안 떠 있음. `systemctl status apro.service` 확인 |
| `apro-cert-renew` 매번 실패 | 인증서가 아직 발급 안 됨. `infra/nginx/ssl/README.md` 의 최초 발급 절차 먼저 |
| `journalctl` 에 한글 깨짐 | `journalctl -u <unit> --output=cat` 또는 `LANG=ko_KR.UTF-8 journalctl ...` |
