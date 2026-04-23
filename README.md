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
├── backend/           # FastAPI + aiomqtt (AWS EC2)
│   ├── app/           # API·WebSocket·MQTT 핸들러·경로 계산
│   └── tests/
├── robot/             # RPi5 Ubuntu 24.04 Server + ROS2 Jazzy 워크스페이스
│   ├── src/
│   │   ├── apro_interfaces/    # msg/srv 정의 (PairTrigger, PairEmergencyStop, PairStatus…)
│   │   ├── apro_pair_sync/     # /pair/* 상시 채널 + Coupled Mode 상태머신 (ADR-0006)
│   │   ├── apro_can_bridge/    # RPi5 ↔ NUCLEO CAN 브리지 (ADR-0007)
│   │   └── apro_localization/  # AprilTag + 휠 단순 오도메트리 + (조건부) nav2_amcl (ADR-0004)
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

상세 규칙은 [`docs/git_convention.md`](./docs/git_convention.md) 참조. 요약:

| 브랜치 | 역할 |
|---|---|
| `master` | 최종 배포 브랜치. 안정성이 검증된 코드만 유지. **직접 커밋 금지** |
| `release` | 배포 준비 브랜치. `develop` 기준으로 생성, QA·통합 테스트 후 `master`로 병합 |
| `develop` | 개발 중 기능을 통합하는 브랜치. 모든 feat/fix 브랜치의 병합 대상 |
| `feat/[역할]-{티켓번호}-{기능}` | Epic 단위 기능 개발 브랜치. 완료 후 `develop`으로 병합 |
| `fix/[역할]-{티켓번호}-{기능}` | PR 리뷰 이후 수정 브랜치 |
| `hotfix/{기능 설명}` | 배포 후 긴급 오류 수정. `master`에서 분기 → `master`·`develop` 양쪽 병합 |
| `TIL` | 팀원별 학습 기록 전용 |

**역할 태그**: `BE` 백엔드 · `FE` 프론트엔드 · `HW` 하드웨어 · `FW` 펌웨어 · `ROBOT` 로봇 · `INFRA` 인프라

예: `feat/ROBOT-S14P31A109-105-경로수신`, `fix/FW-S14P31A109-104-DC모터제어`

## 커밋 컨벤션

```
[역할-티켓번호] 태그: 내용
```

> 브랜치는 Epic 기준이지만, 커밋 메시지에는 **Task 티켓 번호**를 사용한다.

예: `[BE-S14P31A109-115] feat: 로봇 위치 수신 API 구현`

| 태그 | 설명 |
|------|------|
| `feat` | 새로운 기능 추가 |
| `fix` | 버그 수정 |
| `docs` | 문서 수정 |
| `style` | 코드 포맷팅 등 로직 변경 없는 경우 |
| `refactor` | 코드 리팩토링 |
| `test` | 테스트 코드 추가 또는 수정 |
| `chore` | 빌드 설정, 패키지 매니저, 주석 추가 등 기타 작업 |
| `hw` | 회로도, BOM, 설계 파일 등 HW 전용 변경사항 |

## PR 컨벤션

PR 제목: `[역할/feat 또는 fix/Epic번호] 기능 설명` (예: `[BE/feat/101] 로봇 위치 수신 API 구현`). PR 본문 템플릿·체크리스트는 [`docs/git_convention.md`](./docs/git_convention.md) 참조.
