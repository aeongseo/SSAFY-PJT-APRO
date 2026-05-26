# apro 데이터베이스

PostgreSQL + TimescaleDB hypertable. ORM 은 SQLAlchemy 2.x.

## 컨테이너 / 접속

- 이미지: `timescale/timescaledb-ha:pg16`
- 호스트명 (docker network): `postgres`
- 포트: 5432 (외부 차단, 컨테이너 내부 전용)
- 기본 DB / user / 비번: `apro` / `apro` / `apro1234` (운영 인계 시 강화 — 백로그)

접속 (EC2 SSH):
```bash
sudo docker exec -it apro-postgres psql -U apro -d apro
```

## ERD

이미지 자산: [`docs/apro_ERD.png`](../docs/apro_ERD.png) (이름은 `apro_ERD.png` 또는 최신 차수)

## 주요 테이블

| 테이블 | 역할 | 비고 |
|---|---|---|
| `apriltag` | 노드 좌표 (entry / slot / exit / standby / aisle) | seed 가 부팅 시 채움 |
| `parking_slot` | 슬롯 메타 + 상태 (`available` / `occupied` / `reserved`) | `apriltag_id` FK |
| `parking_record` | 입출차 기록 + 차량 번호판 + 슬롯 배정 | `entry_status`, `parking_status` 컬럼 |
| `robot` | 로봇 메타 + 현재 상태 + 페어 ID | 단일 admin 운영 |
| `robot_task` | 로봇별 태스크 (move / pick / drop / standby) | `status`: pending → in_progress → done/cancelled |
| `emergency_log` | 비상 이벤트 (estop / 통신 끊김 등) | `resolved_at` NULL = 미해결 |
| `robot_location_log` | 시계열 위치 로그 (TimescaleDB hypertable) | retention 30일 |
| `robot_status_log` | 시계열 상태 변경 로그 (hypertable) | retention 90일 |
| `alembic_version` | alembic 현재 head | `init_db` 가 stamp |

상세 컬럼은 `backend/apro/models/*.py` 또는 `backend/apro/alembic/versions/` 의 마이그레이션 파일 참조.

## TimescaleDB hypertable

- `robot_location_log`, `robot_status_log` 가 hypertable
- chunk 자동 분할 (`time` 컬럼 기준)
- retention 정책: N일 지나면 백그라운드 worker 가 자동 chunk drop
  - location: 기본 30일 (`LOCATION_LOG_RETENTION_DAYS`)
  - status: 기본 90일 (`STATUS_LOG_RETENTION_DAYS`)
- 환경변수로 override 가능

`init_db()` 가 부팅 시 `create_hypertable(if_not_exists=TRUE)` + `add_retention_policy(if_not_exists=TRUE)` 호출 — 멱등.

## 시드 데이터

`backend/apro/seed.py` 가 lifespan 진입 시 호출. 각 테이블에 `existing > 0 → SKIP`. 멱등.

- apriltag (시연: 9개 / 풀맵: 51개 — `PARKING_COLS` 로 분기)
- robot1 / robot2 (상호 페어, standby 노드 배치)
- 슬롯 (P1-7, P2-7 등)
- 샘플 parking_record / robot_task / emergency_log (UI 초기화면용)

## 마이그레이션 (alembic)

상세 절차는 [OPERATIONS.md](OPERATIONS.md#데이터베이스-마이그레이션-alembic).

요약:
- 모델 변경 → `alembic revision --autogenerate`
- 생성된 versions 파일 검토 (위험 패턴 사람 눈으로)
- 머지 후 EC2 에서 `alembic upgrade head` 수동 실행
- 부팅 시 자동 적용 X (운영 안전 우선)

## 백업

상세: [OPERATIONS.md](OPERATIONS.md) 의 alembic 적용 절차 안 "1) 적용 전 DB 백업" 참고.

```bash
sudo docker exec apro-postgres pg_dump -U apro -d apro > backup-$(date +%Y%m%d).sql
```

INFRA-293 (운영 자동화) 에서 systemd timer 로 매일 03:00 KST 자동 백업 예정.

## retention 정책 변경

`/etc/apro/.env` 에 다음 추가 (또는 변경) → backend force-recreate:
```
LOCATION_LOG_RETENTION_DAYS=14
STATUS_LOG_RETENTION_DAYS=60
```

> 변경 후 init_db 가 `add_retention_policy` 를 다시 호출하지만 이미 등록된 정책은 갱신 안 됨. 변경 반영하려면 운영자가 psql 로:
> ```sql
> SELECT remove_retention_policy('robot_location_log');
> SELECT add_retention_policy('robot_location_log', INTERVAL '14 days');
> ```

## 외부 노출

- 5432 외부 차단 (AWS SG + docker bridge)
- 백엔드 컨테이너만 docker network 통해 접근
- 운영 인계 시 SG 변경 가능성 있음 → 그때 비번 강화 + TLS 검토
