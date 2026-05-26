"""add (record_id, seq) composite UNIQUE to robot_task

robot_task 테이블에 (record_id, seq) 복합 UNIQUE 제약을 추가한다.

배경:
  하나의 주차 기록(record_id)에 대해 디스패처/예약 로직이 중복 발행되어
  동일 seq 의 태스크가 두 번 INSERT 되는 경합을 DB 레벨에서 차단한다.
  애플리케이션 코드의 race condition 으로 인한 중복 발행을 무결성 제약으로 막는
  최후의 방어선 역할을 한다.

  - record_id 가 NULL 인 standby 태스크는 Postgres 기본 동작상 NULL 끼리는
    충돌로 보지 않기 때문에 제약을 통과한다 (의도된 동작).
  - 기존 데이터에 동일 (record_id, seq) 쌍이 존재하면 ALTER 가 실패하므로
    upgrade 전에 데이터 정합성을 확인해야 한다.

멱등성:
  IF NOT EXISTS 로 감싸 신규 환경(create_all 로 이미 제약이 만들어진 경우)에서도
  안전하게 통과한다.

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-05-12

"""
from typing import Sequence, Union

from alembic import op


revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, Sequence[str], None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """robot_task 에 (record_id, seq) 복합 UNIQUE 제약을 추가한다."""
    # Postgres 의 ADD CONSTRAINT 자체에는 IF NOT EXISTS 가 없으므로
    # pg_constraint 를 조회해 존재 여부를 확인한 뒤 추가한다.
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'uq_robot_task_record_seq'
            ) THEN
                ALTER TABLE robot_task
                ADD CONSTRAINT uq_robot_task_record_seq UNIQUE (record_id, seq);
            END IF;
        END$$;
        """
    )


def downgrade() -> None:
    """추가한 UNIQUE 제약을 제거한다."""
    op.execute(
        "ALTER TABLE robot_task DROP CONSTRAINT IF EXISTS uq_robot_task_record_seq"
    )
