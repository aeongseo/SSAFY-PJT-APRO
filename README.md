# S14P31A109 — 스마트 주차 플랫폼

두 대의 자율 AGV가 쌍을 이뤄 차량 모형을 앞뒤로 나눠 들어 올려 자동 주차·출차하는 시스템.
현대위아 APRO 주차 로봇을 레퍼런스로 삼아 핵심 원리(페어 리프팅·LiDAR·VDA5050)를 축소 구현한다.

전체 기획 문서는 [`docs/final_pjt_plan.md`](./docs/final_pjt_plan.md), 주요 설계 결정은 [`docs/adr/`](./docs/adr/) 참조.

## 레포지토리 구조

```
S14P31A109/
├── docs/              # 기획서·ADR·레퍼런스 보고서·도면
│   ├── final_pjt_plan.md
│   ├── adr/           # Architecture Decision Records (0001~0009)
│   └── robot/         # 로봇 회로도·평면도
├── frontend/          # React 단일 앱 (입차 키오스크 + 관리자 대시보드, 라우팅 분리)
├── backend/           # FastAPI + aiomqtt (AWS Lightsail)
│   ├── app/           # API·WebSocket·MQTT 핸들러·경로 계산
│   └── tests/
├── robot/             # RPi5 Ubuntu 24.04 Server + ROS2 Jazzy 워크스페이스
│   ├── src/
│   │   ├── apro_interfaces/    # msg/srv 정의 (PairTrigger, PairEmergencyStop, PairStatus…)
│   │   ├── apro_pair_sync/     # 페어 내부 ROS2 크로스-토픽 (ADR-0006)
│   │   ├── apro_can_bridge/    # RPi5 ↔ NUCLEO CAN 브리지 (ADR-0007)
│   │   └── apro_localization/  # AprilTag + nav2_amcl + EKF 결합 (ADR-0004)
│   └── scripts/       # CAN 활성화·ROS_DOMAIN_ID 설정 등
├── firmware/          # NUCLEO-F446RE FreeRTOS (STM32CubeIDE)
├── shared/            # 언어 독립 계약
│   └── vda5050/       # order/state/connection JSON 스키마 (ADR-0008)
├── infra/             # 배포 설정
│   ├── nginx/         # 리버스 프록시·TLS
│   ├── mosquitto/     # MQTT 브로커·ACL
│   └── systemd/       # 서비스 유닛 파일
├── hardware/          # CAD(STL/STEP)·BOM·배선도
├── scripts/           # 루트 레벨 유틸리티 스크립트
└── TIL/               # 팀원별 학습 기록
```

## 브랜치 전략

- `master` — 배포/시연 브랜치. 안정화 지점 머지만.
- `develop` — 통합 개발 브랜치. 기능 브랜치는 여기서 분기·머지.
- `feature/<scope>-<desc>`, `fix/<scope>-<desc>` — 스코프는 위 모노레포 최상위 디렉토리명(`frontend`·`backend`·`robot`·`firmware`·`infra`·`docs`) 사용.
- `TIL` — 학습 기록 전용.

## 커밋 컨벤션

```
<타입>: <제목>
```

| 타입 | 설명 |
|------|------|
| `feat` | 새로운 기능 추가 |
| `fix` | 버그 수정 |
| `docs` | 문서 수정 (README, TIL 등) |
| `style` | 코드 포맷팅, 세미콜론 누락 등 (기능 변경 없음) |
| `refactor` | 코드 리팩토링 (기능 변경 없음) |
| `test` | 테스트 코드 추가 및 수정 |
| `chore` | 빌드, 설정 파일 등 기타 변경 |
| `design` | UI/UX 디자인 변경 |
| `rename` | 파일 또는 폴더명 수정 |
| `remove` | 파일 삭제 |
