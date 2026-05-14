# Mosquitto 인증 활성화 가이드 (INFRA-275)

dev 환경은 `allow_anonymous true` 로 두고 운영 EC2 에서만 인증을 켠다. firmware
측 username/password 합의가 끝난 시점에 아래 절차로 활성화.

## 1) password 파일 생성

```bash
# 운영 EC2 또는 빌드 머신에서 실행 (호스트 mosquitto 미설치 환경 가정).
# mosquitto 컨테이너 이미지에 들어 있는 mosquitto_passwd 를 사용한다.

cd /var/lib/jenkins/workspace/apro-deploy  # 또는 본인 repo 위치
docker run --rm \
    -v "$(pwd)/infra/mosquitto/config:/m" \
    eclipse-mosquitto:2 \
    sh -c "mosquitto_passwd -c -b /m/passwd apro-backend <SECURE_PASSWORD>"

# 로봇 자격증명 추가 (-c 제외, append 모드).
docker run --rm \
    -v "$(pwd)/infra/mosquitto/config:/m" \
    eclipse-mosquitto:2 \
    sh -c "mosquitto_passwd -b /m/passwd robot1 <ROBOT1_PASSWORD>"

docker run --rm \
    -v "$(pwd)/infra/mosquitto/config:/m" \
    eclipse-mosquitto:2 \
    sh -c "mosquitto_passwd -b /m/passwd robot2 <ROBOT2_PASSWORD>"
```

생성된 `infra/mosquitto/config/passwd` 는 **git 에 commit 하지 않는다**.
`.gitignore` 에 이미 패턴 추가돼 있는지 확인할 것.

## 2) ACL 파일 생성

```bash
cp infra/mosquitto/config/acl.example infra/mosquitto/config/acl
# 필요하면 acl 파일 수정 (사용자 추가 / 토픽 패턴 변경).
```

## 3) mosquitto.conf 활성화

`infra/mosquitto/config/mosquitto.conf` 에서 다음 라인 주석 해제 + 토글:

```diff
- allow_anonymous true
- # password_file /mosquitto/config/passwd
- # acl_file      /mosquitto/config/acl
+ allow_anonymous false
+ password_file /mosquitto/config/passwd
+ acl_file      /mosquitto/config/acl
```

## 4) 운영 .env 갱신

`/etc/apro/.env` 에 backend 자격증명 채움:

```
MQTT_USERNAME=apro-backend
MQTT_PASSWORD=<SECURE_PASSWORD>
```

## 5) 컨테이너 재시작

```bash
docker compose restart mosquitto backend
docker compose logs --tail 20 mosquitto
docker compose logs --tail 20 backend
```

backend 로그에 `MQTT broker connected (... ) [as apro-backend]` 가 떠야 정상.

## 6) firmware 측 동기화

robot1/robot2 가 새 username/password 로 connect 하도록 펌웨어 환경 갱신.
연결 안 되면 mosquitto 로그에 `Connection refused: not authorised` 로 확인 가능.

## 인증 비활성화 (롤백)

문제 발생 시 mosquitto.conf 의 변경을 되돌리고 `restart mosquitto` 만 하면
dev 동작으로 복귀한다.
