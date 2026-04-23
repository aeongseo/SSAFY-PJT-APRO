# Architecture Decision Records (ADR)

이 폴더는 프로젝트 진행 중 내린 주요 설계 결정을 기록한다. 각 ADR은 **배경 → 결정 → 결과 → 고려한 대안** 구조로 작성되며, 한 번 확정된 결정은 변경 시 새 ADR로 덮어쓰지 않고 기존 문서의 상태를 `폐기(deprecated)` 또는 `대체됨(superseded by ADR-XXXX)`로 표기한 뒤 새 ADR을 추가한다. 이 원칙으로 결정의 역사가 리포지토리에 남는다.

## 목록

| 번호 | 제목 | 상태 |
|---|---|---|
| [0001](./0001-mvp-scope.md) | MVP 범위 정의 | 채택 |
| [0002](./0002-pair-lifting-front-rear-split.md) | 페어 리프팅 — 앞뒤 분담 | 채택 |
| [0003](./0003-wheel-detection-lidar.md) | 바퀴 인식은 LiDAR 기반 | 채택 |
| [0004](./0004-localization-apriltag-amcl-hybrid.md) | 위치 인식 — AprilTag 우선, 필요 시 LiDAR/AMCL 보정 | 채택 |
| [0005](./0005-path-planning-server-direct.md) | 경로 계산은 서버 직접, Nav2 planner 미사용 | 채택 |
| [0006](./0006-pair-sync-ros2-cross-topic.md) | 쌍 동기화 — Pair Identity / Channel / Coupled Mode 3층 분리 | 채택 |
| [0007](./0007-internal-comm-can.md) | 로봇 내부 RPi5↔NUCLEO 통신은 CAN | 채택 |
| [0008](./0008-vda5050-core-compliance.md) | VDA5050 코어 준수 | 채택 |
| [0009](./0009-retrieval-ux-admin-only.md) | 출차 UX — 관제 센터에서만 수행 | 채택 |

## ADR 템플릿

새 ADR을 추가할 때는 아래 구조를 따른다.

```markdown
# ADR-XXXX: 제목

**상태**: 채택 (YYYY-MM-DD)
**결정자**: (팀 회의·담당자 등)

## 배경

해결해야 할 문제·상황. 결정을 내려야 하는 이유.

## 결정

실제로 무엇을 하기로 했는가. 구현자가 바로 따라갈 수 있을 만큼 구체적으로.

## 결과

결정에 따라 무엇이 달라지는가. 새로 생기는 의무·포기하는 옵션·영향 범위.

## 고려했던 대안

다른 선택지와 왜 채택하지 않았는지.
```
