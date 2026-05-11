"""add offline to robot_status enum

robot_status Enum 타입에 'offline' 값을 추가한다.

배경:
  connection 토픽(uagv/v2/apro/{robot_code}/connection) 의 LWT 메시지를 수신했을 때
  로봇을 오프라인으로 표시하려면 status Enum 에 'offline' 값이 존재해야 한다.

PostgreSQL Enum 주의사항:
  - ALTER TYPE ... ADD VALUE 는 트랜잭션 블록 안에서 실행할 수 없다.
    alembic 은 기본적으로 마이그레이션을 단일 트랜잭션으로 감싸므로,
    autocommit_block() 으로 감싸 트랜잭션 밖에서 실행되도록 한다.
  - PostgreSQL 은 Enum 값 '제거' 를 지원하지 않는다.
    따라서 downgrade 는 안전하게 no-op 처리한다 (값이 남아있어도 무해).

Revision ID: a1f2c3b4d5e6
Revises:
Create Date: 2026-05-11

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "a1f2c3b4d5e6"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """robot_status Enum 에 'offline' 값을 추가한다."""
    # ALTER TYPE ... ADD VALUE 는 트랜잭션 안에서 실행할 수 없으므로
    # autocommit_block() 으로 감싸 alembic 의 단일 트랜잭션을 일시적으로 해제한다.
    with op.get_context().autocommit_block():
        # IF NOT EXISTS 로 멱등성을 확보 — 이미 값이 있어도 에러 없이 통과한다.
        op.execute("ALTER TYPE robot_status ADD VALUE IF NOT EXISTS 'offline'")


def downgrade() -> None:
    """PostgreSQL 은 Enum 값 제거를 지원하지 않으므로 no-op."""
    # 값을 굳이 제거하려면 새 Enum 타입을 만들고 컬럼 타입을 교체한 뒤 기존 타입을
    # DROP 해야 한다. 운영 위험 대비 이득이 거의 없으므로 의도적으로 no-op 으로 둔다.
    pass
