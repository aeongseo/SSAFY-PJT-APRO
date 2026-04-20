# infra

AWS Lightsail 배포용 설정 파일 모음.

- `nginx/` — 리버스 프록시 설정, Let's Encrypt TLS, 정적 서빙.
- `mosquitto/` — MQTT 브로커 설정, ACL, TLS(8883).
- `systemd/` — FastAPI 백엔드, Mosquitto 서비스 유닛.

UFW 허용 포트: 22, 80, 443, 8883.
