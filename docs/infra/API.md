# apro REST API

FastAPI 자동 생성 Swagger UI 가 동작 중인 OpenAPI 스펙이 단일 진실. 본 문서는
권한 모델 / 응답 스키마 / 엔드포인트 빠른 색인 위주.

## Swagger UI

```
https://k14a109.p.ssafy.io/docs        # OpenAPI 자동 UI
https://k14a109.p.ssafy.io/openapi.json # 머신 판독용
```

dev 에서는 `http://localhost:8000/docs`.

## Base URL & 버전

- 운영: `https://k14a109.p.ssafy.io/api/v1`
- dev : `http://localhost:8000/api/v1` (Vite proxy 통해 `http://localhost:5173/api/v1` 도 가능)

## 권한 모델 (INFRA-292)

| 분류 | 인증 | 사용처 |
|---|---|---|
| `POST /parking/entry`, `/exit` | public | 키오스크 (불특정 이용자) |
| `GET  /slots` | public | 키오스크 빈자리 표시 (차량 정보 미포함) |
| `POST /auth/login` | public | 어드민 로그인 — JWT 발급 |
| 그 외 `GET /*` | **admin** | 어드민 대시보드 |
| `POST/PATCH /robots/{id}/{estop,resume}`, `/tasks/{id}/cancel`, `/emergency-logs/{id}/resolved` | **admin** | 운영자 액션 |
| WS `/ws/*` | **admin** (`?token=<jwt>`) | 실시간 스트림 |

어드민 토큰 발급 → 헤더 `Authorization: Bearer <token>` 첨부. WS 는 query 파라미터.
토큰 회전 / 비번 변경 절차는 [OPERATIONS.md](OPERATIONS.md) 참조.

## 표준 응답 스키마 (INFRA-289)

모든 4xx / 5xx 응답은 다음 형태:

```json
{
  "code": "http_401",
  "message": "유효하지 않은 토큰입니다.",
  "request_id": "f924296216bb4aba"
}
```

- `code` — `http_<status>` 또는 `validation_error` / `internal_error`
- `message` — 사용자에게 보여줄 일반화된 메시지 (내부 정보 비노출)
- `request_id` — `X-Request-ID` 헤더의 correlation ID. 운영 로그에서 같은 값으로 필터링 가능

422 응답에는 추가로 `errors` 배열 (Pydantic validation 결과).

## 엔드포인트 색인

### 1. 입출차 (`/api/v1/parking`)
| Method | Path | 설명 |
|---|---|---|
| POST | `/entry` | 키오스크 입차 요청 — 슬롯 + 로봇 배정 |
| POST | `/exit` | 키오스크 출차 요청 — 로봇 큐 등록 |
| GET  | `/records` | 어드민 — 입출차 기록 목록 (페이지네이션 + 필터) |
| GET  | `/records/{id}` | 어드민 — 기록 상세 + 연결된 태스크 이력 |

### 2. 슬롯 (`/api/v1/slots`)
| Method | Path | 설명 |
|---|---|---|
| GET | `/` | public — 슬롯 목록 + 빈자리 수 (차량 정보 제외) |
| GET | `/{id}` | 어드민 — 슬롯 상세 + 현재 점유 차량 정보 |

### 3. 로봇 (`/api/v1/robots`)
| Method | Path | 설명 |
|---|---|---|
| GET   | `/` | 어드민 — 로봇 목록 |
| GET   | `/{id}` | 어드민 — 로봇 상세 + 현재 태스크 + 마지막 위치 |
| GET   | `/{id}/history` | 어드민 — 상태 변경 이력 (시계열) |
| GET   | `/{id}/location/latest` | 어드민 — 최신 위치 |
| GET   | `/{id}/location/history` | 어드민 — 궤적 (시계열) |
| POST  | `/{id}/estop` | 어드민 — VDA5050 instantAction stopPause 발행 |
| POST  | `/{id}/resume` | 어드민 — VDA5050 instantAction resume 발행 |

### 4. 태스크 (`/api/v1/tasks`)
| Method | Path | 설명 |
|---|---|---|
| GET   | `/` | 어드민 — 태스크 목록 (robot_id / status 필터) |
| GET   | `/{id}` | 어드민 — 태스크 상세 (path 포함) |
| PATCH | `/{id}/cancel` | 어드민 — pending / in_progress 태스크 취소 |

### 5. 긴급 로그 (`/api/v1/emergency-logs`)
| Method | Path | 설명 |
|---|---|---|
| GET   | `/` | 어드민 — 긴급 로그 목록 |
| PATCH | `/{id}/resolved` | 어드민 — 해결 표시 (`resolved_at = now()`) |

### 6. AprilTag (`/api/v1/apriltags`)
| Method | Path | 설명 |
|---|---|---|
| GET | `/` | 어드민 — 맵 초기화 (zone 필터) |

### 7. 인증 (`/api/v1/auth`)
| Method | Path | 설명 |
|---|---|---|
| POST | `/login` | public — OAuth2 password flow, JWT 발급 |
| GET  | `/me` | 어드민 — 현재 토큰의 사용자 정보 |

### 8. WebSocket (`/api/v1/ws`)
| Path | 설명 |
|---|---|
| `/robots/{id}/location` | 로봇 위치 실시간 push (초기 1회 + 변경 이벤트) |
| `/robots/{id}/status` | 로봇 상태 실시간 push |
| `/parking/status` | 슬롯/주차 변경 이벤트 (초기 push 없음) |

모두 `?token=<jwt>` 필수 — 무토큰 핸드셰이크는 code 4401 로 거절.

## 관련 문서
- 인증 / 비번 회전 — [OPERATIONS.md](OPERATIONS.md)
- 배포 절차 — [DEPLOYMENT.md](DEPLOYMENT.md)
- DB 스키마 — [DATABASE.md](DATABASE.md)
- MQTT 토픽 (로봇 ↔ 백엔드) — [MQTT.md](MQTT.md)
- 자주 발생 문제 — [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
