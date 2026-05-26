# 외부 서비스 정보 — S14P31A109 스마트 주차 플랫폼

본 프로젝트는 **소셜 인증·결제·푸시·외부 SaaS 미사용**. 모든 인프라는 자체 호스팅 (AWS EC2 단일 호스트 + RPi5 2대).

## 1. 사용 중인 외부 서비스 / 인프라

| 분류 | 서비스 | 가입 / 사용 정보 | 활용 목적 |
|---|---|---|---|
| 인프라 호스팅 | AWS EC2 | SSAFY 공통 계정 (개인 가입 불필요) | 운영 서버 (Ubuntu 22.04+) |
| 도메인 | SSAFY 공통 (`*.p.ssafy.io`) | 본 프로젝트: `k14a109.p.ssafy.io` | HTTPS 운영 도메인 |
| TLS 인증서 | Let's Encrypt | 무료, EC2 호스트에서 certbot 자동 발급 | HTTPS, MQTT TLS (8883) |
| 소스 저장소 | GitLab (SSAFY 사내) | `https://lab.ssafy.com/s14-final/S14P31A109` | 소스 + Issue + MR |
| CI/CD | Jenkins (자체 호스팅) | EC2 동일 호스트에서 호스트 포트 8080 | GitLab webhook → 자동 배포 |
| 이슈/Task | Jira (SSAFY 사내) | S14P31A109 프로젝트 | Epic / Task 관리 |

## 2. 자체 호스팅 서비스 (외부 SaaS 아님)

| 서비스 | 이미지 / 버전 | 인증 |
|---|---|---|
| PostgreSQL + TimescaleDB | `timescale/timescaledb-ha:pg16` | `.env` 의 `POSTGRES_USER/PASSWORD` |
| Redis | `redis:7-alpine` | 인증 없음 (내부망 전용) |
| Mosquitto MQTT | `eclipse-mosquitto:2` | dev: anonymous / 운영: `infra/mosquitto/config/passwd` |
| nginx | `nginx:alpine` | — |

## 3. 통신 외부 프로토콜

| 프로토콜 | 상대 | 포트 | 인증 |
|---|---|---|---|
| MQTT (VDA5050 v2) | 로봇 RPi5 ↔ 백엔드 broker | 1883 (내부) / 8883 (TLS) | dev anonymous / 운영 username+password |
| WebSocket | 프론트 ↔ 백엔드 | 443 (nginx) | JWT (Authorization 헤더) |
| REST API | 프론트 ↔ 백엔드 | 443 (nginx) | JWT |
| CAN | RPi5 ↔ NUCLEO-F446RE | SocketCAN can0 (500kbps) | 물리 버스 |

## 4. 외부 서비스 가입 절차 (필요 시 신규 환경 구축용)

본 프로젝트는 SSAFY 인프라 의존이라 외부 가입 단계는 **없음**.
신규 환경에서 본 프로젝트를 운영하려면:

1. **AWS EC2 인스턴스 1개** (Ubuntu 22.04+, t3.medium 권장, UFW 22/80/443/8883 허용)
2. **도메인 1개** (Let's Encrypt 발급 가능한 공개 도메인)
3. **GitLab 또는 GitHub 저장소** (Jenkins webhook 가능)
4. **Jenkins** (호스트 또는 컨테이너)

추가 외부 가입은 불필요합니다.

## 5. 참고 — 사용하지 않는 일반 외부 서비스

| 항목 | 사용 여부 | 비고 |
|---|---|---|
| 소셜 로그인 (Google/Kakao/Naver) | ❌ | 단일 어드민 계정 + JWT |
| 결제 (KG이니시스, 토스, Stripe) | ❌ | 시연 시스템 |
| 푸시 (FCM, APNS) | ❌ | WebSocket 으로 충분 |
| 지도 (Naver/Kakao Map) | ❌ | 자체 SVG 평면도 |
| 음성/이미지 AI | ❌ | — |
| 결제·로그 외부 SaaS (Datadog 등) | ❌ | — |
