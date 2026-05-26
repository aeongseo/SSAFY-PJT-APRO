"""add robot_role column to robot

robot 테이블에 페어 내 역할(leader/follower)을 명시하는 robot_role 컬럼을 추가한다.

배경:
  로봇은 2대 페어로 동작하며, 서버는 리더 로봇에게만 태스크를 발행한다.
  팔로워는 리더가 보내는 속도값으로 움직이므로 태스크 할당 후보에서 제외해야 한다.
  기존 스키마에는 페어 관계(pair_id)만 있고 역할 구분이 없어,
  코드가 ID 순서 등으로 역할을 추론해야 했다. 이를 DB 차원에서 명시한다.

  - robot_role ENUM('leader','follower'), NOT NULL, DEFAULT 'leader'
  - 단독 로봇(pair_id=NULL) 도 기본값 leader 로 자연스럽게 후보에 포함된다.

백필 정책:
  - 페어가 양방향 매핑된 경우, id 가 작은 쪽을 leader, 큰 쪽을 follower 로 지정.
    (운영 중 SQL UPDATE 한 번으로 언제든 swap 가능. UI 가 붙기 전 임시 정책.)
  - pair_id=NULL 인 단독 로봇은 컬럼 기본값 leader 로 둔다.

멱등성:
  ENUM 타입과 컬럼 모두 IF NOT EXISTS / DO 블록으로 보호한다.
  init_db() 의 create_all() 이 신규 환경에서 이미 컬럼을 만들어둘 수 있어 필요.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-05-15

"""
from typing import Sequence, Union

from alembic import op


revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """robot 에 robot_role ENUM 컬럼을 추가하고 기존 로봇을 백필한다."""
    # 1) ENUM 타입 생성 (이미 존재하면 skip).
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'robot_role') THEN
                CREATE TYPE robot_role AS ENUM ('leader', 'follower');
            END IF;
        END$$;
        """
    )

    # 2) 컬럼 추가. 기본값 leader, NOT NULL.
    #    DEFAULT 가 걸려 있으므로 ADD COLUMN 시 기존 행에는 자동으로 leader 가 채워진다.
    op.execute(
        "ALTER TABLE robot "
        "ADD COLUMN IF NOT EXISTS robot_role robot_role NOT NULL DEFAULT 'leader'"
    )

    # 3) 페어가 매핑된 로봇에 대해 id 큰 쪽을 follower 로 백필.
    #    A.pair_id=B 이고 A.id < B.id 이면 B 가 follower.
    #    상호 참조가 깨진(단방향) 페어는 안전을 위해 건드리지 않고 leader 로 둔다.
    op.execute(
        """
        UPDATE robot AS f
        SET robot_role = 'follower'
        FROM robot AS l
        WHERE l.pair_id = f.id
          AND f.pair_id = l.id
          AND l.id < f.id
        """
    )


def downgrade() -> None:
    """추가한 컬럼과 ENUM 타입을 역순으로 제거한다."""
    op.execute("ALTER TABLE robot DROP COLUMN IF EXISTS robot_role")
    op.execute("DROP TYPE IF EXISTS robot_role")
