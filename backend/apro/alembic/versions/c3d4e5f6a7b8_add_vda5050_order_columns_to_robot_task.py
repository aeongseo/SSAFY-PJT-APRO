"""add VDA5050 order_id and order_update_id columns to robot_task

robot_task 테이블에 VDA5050 Order 식별자 컬럼을 추가한다.

배경:
  VDA5050 Order 발행 시 동일 order_id 를 유지하면서 order_update_id 만 증가시켜
  로봇이 같은 order 의 경로 갱신을 식별할 수 있도록 한다.
  - order_id        : 최초 발행 시 생성한 UUID v4 (36자), 경로 수정 후에도 동일 유지.
  - order_update_id : 경로 수정 시 1씩 증가, 더 높은 값을 수신하면 로봇이 경로 교체.

멱등성:
  init_db() 의 create_all() 이 현재 모델 기준으로 테이블을 생성하므로
  신규 설치 환경에서는 이미 두 컬럼이 존재한 채로 마이그레이션이 실행된다.
  ADD COLUMN IF NOT EXISTS 를 사용해 컬럼이 있으면 그냥 통과하도록 한다.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-05-12

"""
from typing import Sequence, Union

from alembic import op


revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """robot_task 에 order_id / order_update_id 컬럼을 추가한다."""
    # order_id: UUID v4 문자열 (36자), nullable.
    # IF NOT EXISTS: create_all() 로 이미 컬럼이 생성된 신규 환경에서도 안전하게 통과한다.
    op.execute(
        "ALTER TABLE robot_task "
        "ADD COLUMN IF NOT EXISTS order_id VARCHAR(36)"
    )

    # order_update_id: 정수, NOT NULL, 기본값 0.
    # 기존 행에는 DEFAULT 0 이 채워진다.
    op.execute(
        "ALTER TABLE robot_task "
        "ADD COLUMN IF NOT EXISTS order_update_id INTEGER NOT NULL DEFAULT 0"
    )


def downgrade() -> None:
    """추가한 두 컬럼을 제거한다."""
    op.execute(
        "ALTER TABLE robot_task DROP COLUMN IF EXISTS order_update_id"
    )
    op.execute(
        "ALTER TABLE robot_task DROP COLUMN IF EXISTS order_id"
    )
