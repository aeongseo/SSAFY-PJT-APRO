"""add robot_status_log time-series table

robot_status_log 시계열 테이블을 신규 생성한다.
   - (time, robot_id) 복합 PK
   - status (varchar), task_id (nullable FK → robot_task)
   - TimescaleDB hypertable 변환 (시간 파티셔닝)
   - retention policy 90일

배경:
  EP-71 상태 로깅. state_handler / connection_handler / E-stop·Resume 라우터에서
  robot.status 가 변경될 때마다 한 행씩 적재된다. /robots/{id}/history 엔드포인트가
  이 테이블을 시간순으로 조회한다.

멱등성:
  init_db() 의 create_all 도 같은 테이블을 만들 수 있으므로 IF NOT EXISTS / if_not_exists
  로 안전하게 통과시킨다. 신규 deploy 환경에서는 이 마이그레이션이 단독으로
  테이블·hypertable·retention 을 모두 갖추고, 기존 환경에서도 다시 실행해도 무해하다.

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-05-13

"""
from typing import Sequence, Union

from alembic import op


revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, Sequence[str], None] = "e5f6a7b8c9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """robot_status_log 테이블 + hypertable + retention 정책을 생성한다."""
    # 1) 테이블 생성. 컬럼/제약 모두 IF NOT EXISTS 로 안전.
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS robot_status_log (
            time     timestamptz NOT NULL,
            robot_id integer     NOT NULL REFERENCES robot(id),
            status   varchar(20) NOT NULL,
            task_id  integer     REFERENCES robot_task(id),
            PRIMARY KEY (time, robot_id)
        )
        """
    )

    # 2) 보조 인덱스 (robot_id, time). PK 가 (time, robot_id) 라
    #    robot_id 단독 필터 + 시간 정렬 쿼리에는 prefix 가 안 맞기 때문.
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_robot_status_log_robot_time
        ON robot_status_log (robot_id, time)
        """
    )

    # 3) TimescaleDB hypertable 변환. 이미 hypertable 이면 NOTICE 만 출력.
    op.execute(
        "SELECT create_hypertable("
        "'robot_status_log', 'time', "
        "if_not_exists => TRUE)"
    )

    # 4) Retention 정책. 90일 이전 chunk 자동 DROP.
    op.execute(
        "SELECT add_retention_policy("
        "'robot_status_log', "
        "INTERVAL '90 days', "
        "if_not_exists => TRUE)"
    )


def downgrade() -> None:
    """robot_status_log 테이블과 부속 정책을 모두 제거한다."""
    # retention 정책 먼저 제거 (테이블 DROP 시 자동 정리되지만 명시적으로).
    op.execute(
        "SELECT remove_retention_policy('robot_status_log', if_exists => TRUE)"
    )
    op.execute("DROP TABLE IF EXISTS robot_status_log CASCADE")
