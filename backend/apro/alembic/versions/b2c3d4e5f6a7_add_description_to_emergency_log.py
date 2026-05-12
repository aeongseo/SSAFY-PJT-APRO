"""add description column to emergency_log

emergency_log 테이블에 description(TEXT, nullable) 컬럼을 추가한다.

배경:
  VDA5050 state.errors[].errorDescription 필드를 그대로 저장하기 위한 컬럼.
  같은 reason(enum) 이라도 발생 맥락이 다를 수 있어 사람이 읽을 수 있는
  설명을 함께 보관해 대시보드 알림 및 운영 추적에 활용한다.

멱등성:
  init_db() 의 create_all() 이 현재 모델 기준으로 테이블을 생성하므로,
  신규 설치 환경에서는 이미 description 컬럼이 존재한 채로 마이그레이션이 실행된다.
  ADD COLUMN IF NOT EXISTS 를 사용해 컬럼이 있으면 그냥 통과하도록 한다.

Revision ID: b2c3d4e5f6a7
Revises: a1f2c3b4d5e6
Create Date: 2026-05-12

"""
from typing import Sequence, Union

from alembic import op


revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1f2c3b4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """emergency_log.description TEXT NULL 컬럼을 추가한다."""
    # IF NOT EXISTS: create_all() 로 이미 컬럼이 생성된 신규 환경에서도 안전하게 통과한다.
    op.execute(
        "ALTER TABLE emergency_log ADD COLUMN IF NOT EXISTS description TEXT"
    )


def downgrade() -> None:
    """description 컬럼을 제거한다."""
    op.execute(
        "ALTER TABLE emergency_log DROP COLUMN IF EXISTS description"
    )
