"""make apriltag.zone nullable

apriltag.zone 컬럼을 NULL 허용으로 변경한다.

배경:
  시연/풀맵에서 통로(aisle) 노드는 entry/slot/exit/standby 어디에도 해당하지
  않는 단순 경유점이다. 이 노드들의 zone 을 NULL 로 두어 의미를 명시한다.
  기존 AprilTagZone enum(entry/slot/exit/standby) 은 그대로 유지하고, NULL 만
  추가로 허용한다.

Revision ID: a7b8c9d0e1f2
Revises: f6a7b8c9d0e1
Create Date: 2026-05-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "apriltag",
        "zone",
        existing_type=sa.String(length=20),
        nullable=True,
    )


def downgrade() -> None:
    # NULL 데이터가 있으면 다운그레이드 실패할 수 있으므로 사전에 채워야 한다.
    op.alter_column(
        "apriltag",
        "zone",
        existing_type=sa.String(length=20),
        nullable=False,
    )
