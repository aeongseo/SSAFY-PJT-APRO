"""add description column to emergency_log

emergency_log 테이블에 description(TEXT, nullable) 컬럼을 추가한다.

배경:
  VDA5050 state.errors[].errorDescription 필드를 그대로 저장하기 위한 컬럼.
  같은 reason(enum) 이라도 발생 맥락이 다를 수 있어 사람이 읽을 수 있는
  설명을 함께 보관해 대시보드 알림 및 운영 추적에 활용한다.

Revision ID: b2c3d4e5f6a7
Revises: a1f2c3b4d5e6
Create Date: 2026-05-12

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1f2c3b4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """emergency_log.description TEXT NULL 컬럼을 추가한다."""
    # 기존 행이 있을 수 있으므로 nullable=True 로 추가한다 (백필 불필요).
    op.add_column(
        "emergency_log",
        sa.Column("description", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    """description 컬럼을 제거한다."""
    op.drop_column("emergency_log", "description")
