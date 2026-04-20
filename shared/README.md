# shared

언어·프레임워크 독립적인 **공용 계약**. 서버·로봇·프론트엔드가 동일 스키마를 참조해 각 언어 타입(Pydantic / ROS2 msg / TypeScript)을 생성한다.

## vda5050/

VDA5050 코어 3토픽 JSON 스키마 (ADR-0008):

- `order.schema.json` — 서버 → 로봇 경로 DAG
- `state.schema.json` — 로봇 → 서버 상태 (100ms 주기)
- `connection.schema.json` — MQTT Last Will and Testament

토픽 네이밍: `uagv/v2/apro/<robotId>/<topic>` (`robotId`는 `robot1`·`robot2`).
