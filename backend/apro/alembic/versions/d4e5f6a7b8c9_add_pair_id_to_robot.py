"""add pair_id self-referential FK to robot

robot 테이블에 페어 로봇을 가리키는 자기참조 FK 컬럼 pair_id 를 추가한다.

배경:
  로봇은 항상 2대가 고정 페어로 동작하지만, 기존 스키마에는 페어 관계를
  표현하는 컬럼이 없어 애플리케이션 코드가 robot_code 순서 등으로 페어를
  추론해야 했다. 이를 DB 차원에서 명시하기 위해 자기참조 FK 를 도입한다.

  - pair_id  : 짝이 되는 robot.id (자기참조 FK, nullable)
  - UNIQUE   : 한 로봇이 두 짝을 가지는 상황을 DB 가 막는다
  - 매핑     : A.pair_id=B, B.pair_id=A 양방향으로 채워야 짝이 성립한다

멱등성:
  init_db() 의 create_all() 이 현재 모델 기준으로 테이블을 생성하므로
  신규 설치 환경에서는 이미 컬럼/제약이 존재한 채로 마이그레이션이 실행된다.
  ADD COLUMN IF NOT EXISTS / IF NOT EXISTS 를 사용해 안전하게 통과시킨다.

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-05-12

"""
from typing import Sequence, Union

from alembic import op


revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """robot 에 pair_id 컬럼 + 자기참조 FK + UNIQUE 제약을 추가한다."""
    # 1) pair_id 컬럼 추가 (nullable). 신규 로봇이 아직 페어가 없을 수도 있으므로 NULL 허용.
    op.execute(
        "ALTER TABLE robot "
        "ADD COLUMN IF NOT EXISTS pair_id INTEGER"
    )

    # 2) 자기참조 FK. robot.pair_id → robot.id.
    #    IF NOT EXISTS 는 Postgres 9.6+ 의 ADD CONSTRAINT 에는 직접 못 쓰므로
    #    DO 블록으로 존재 여부를 확인 후 추가한다.
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'fk_robot_pair_id'
            ) THEN
                ALTER TABLE robot
                ADD CONSTRAINT fk_robot_pair_id
                FOREIGN KEY (pair_id) REFERENCES robot(id);
            END IF;
        END$$;
        """
    )

    # 3) UNIQUE 제약. "한 로봇은 최대 한 짝" 을 DB 가 강제한다.
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint WHERE conname = 'uq_robot_pair_id'
            ) THEN
                ALTER TABLE robot
                ADD CONSTRAINT uq_robot_pair_id UNIQUE (pair_id);
            END IF;
        END$$;
        """
    )

    # NOTE: 실제 페어 매핑 (A.pair_id=B, B.pair_id=A) 은 시드 스크립트 또는
    #       운영자가 별도로 채워야 한다. 이 마이그레이션은 스키마 변경만 담당한다.


def downgrade() -> None:
    """추가한 UNIQUE / FK / 컬럼을 역순으로 제거한다."""
    op.execute(
        "ALTER TABLE robot DROP CONSTRAINT IF EXISTS uq_robot_pair_id"
    )
    op.execute(
        "ALTER TABLE robot DROP CONSTRAINT IF EXISTS fk_robot_pair_id"
    )
    op.execute(
        "ALTER TABLE robot DROP COLUMN IF EXISTS pair_id"
    )
