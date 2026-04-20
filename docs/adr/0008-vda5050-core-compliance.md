# ADR-0008: VDA5050 코어 준수

**상태**: 채택 (2026-04-20)

## 배경

VDA5050은 독일 VDA/VDMA가 제정한 AGV/AMR과 FMS(Fleet Management System) 간 통신 표준으로, MQTT 위에 JSON 메시지 스키마를 정의한다. 토픽 구조는 `uagv/v2/<manufacturer>/<serialNumber>/<topic>`이며, 공통 헤더(`headerId`·`timestamp`·`version`·`manufacturer`·`serialNumber`)가 모든 메시지에 포함된다.

전체 스펙 준수는 공수가 크고 MVP에 불필요하다. 경량 차용(토픽 이름만)은 표준 호환 어필이 약하다. 그 중간인 코어 준수가 현실적 지점이다.

## 결정

**VDA5050의 코어 3개 토픽을 스펙에 맞게 구현한다.**

- **`order`** (관제 → 로봇): 목표 경로를 `nodes`·`edges` DAG로 기술. 서버의 경로 계산 결과(ADR-0005)를 이 형식으로 발행.
- **`state`** (로봇 → 관제): 현재 위치(x, y, θ), 속도, 배터리, 에러 코드, 수행 중 노드·엣지 ID, 작업 상태. 100ms 주기.
- **`connection`** (로봇 → 관제, LWT): 온라인/오프라인 상태. Last Will and Testament로 끊김 즉시 감지.

다음은 MVP에서 **구현하지 않고 스트레치**로 둔다.

- `instantActions` — 즉시 명령(e-stop, 리프트 트리거 등). MVP에서는 `order` 내부 action 필드로 대체.
- `factsheet` — 로봇 능력 카탈로그. MVP에서는 하드코딩.
- `visualization` — 저빈도 위치 스트림. MVP에서는 `state`로 충분.

## 결과

- `shared/vda5050/` 아래에 `order.schema.json`·`state.schema.json`·`connection.schema.json` 스키마 파일 배치. 서버·로봇·프론트엔드가 이 스키마를 참조해 각 언어의 타입(Pydantic / ROS2 msg / TypeScript)을 생성한다.
- 토픽 네이밍은 `uagv/v2/apro/<robotId>/<topic>` 형식(제조사 `apro`, robotId는 `robot1`·`robot2`).
- ROS2 측은 `vda5050_connector` 패키지를 고려하되, 커스터마이징 부담이 크면 자체 경량 브릿지(`apro_mqtt_client` 노드)로 구현.
- 서버 `aiomqtt` 클라이언트가 발행·구독 양쪽 담당.

## 고려했던 대안

- **경량 차용**(토픽 이름·공통 헤더만): 표준 어필 약함.
- **풀 준수**(6개 토픽 전부): 공수 과다, MVP 가치 적음.
- **완전 자체 프로토콜**: 산업 표준과의 호환성 상실, 학습 자료로서의 가치 감소.
