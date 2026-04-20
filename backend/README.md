# backend

FastAPI 기반 관제 서버. AWS Lightsail 배포.

- REST: 차량 등록, 출차 요청, 관리자 로그인.
- WebSocket: 관리자 대시보드 실시간 맵 스트림.
- `aiomqtt`: VDA5050 코어 3토픽(`order`/`state`/`connection`) 발행·구독(ADR-0008).
- 경로 계산 모듈: 차량 무게중심 경로 → 전륜/후륜 오프셋 적용 → 로봇별 `order` 생성(ADR-0005).
- DB: PostgreSQL. 최소 스키마는 `vehicles(plate_no, slot_id, parked_at)`(ADR-0009).

스택(예정): Python 3.12 + FastAPI + SQLAlchemy + asyncpg + aiomqtt + Pydantic v2.
