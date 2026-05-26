import os
from logging.config import fileConfig

from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool

from alembic import context

# .env 로드 (로컬 실행 시 DATABASE_URL 등 환경변수 주입)
load_dotenv()

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── DB URL 주입 ───────────────────────────────────────────────────────────────
# alembic.ini의 sqlalchemy.url 대신 환경변수에서 읽어 database.py와 동일한 설정을 사용한다.
def _get_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    user = os.getenv("POSTGRES_USER", "apro")
    pw   = os.getenv("POSTGRES_PASSWORD", "apro1234")
    db   = os.getenv("POSTGRES_DB", "apro")
    host = os.getenv("POSTGRES_HOST", "postgres")
    return f"postgresql+psycopg2://{user}:{pw}@{host}:5432/{db}"

config.set_main_option("sqlalchemy.url", _get_url())

# ── 모델 메타데이터 등록 ──────────────────────────────────────────────────────
# autogenerate가 현재 DB 스키마와 모델을 비교하려면 모든 모델을 import해야 한다.
from models.base import Base          # noqa: E402
import models.apriltag                # noqa: E402, F401
import models.emergency_log           # noqa: E402, F401
import models.parking_record          # noqa: E402, F401
import models.parking_slot            # noqa: E402, F401
import models.robot                   # noqa: E402, F401
import models.robot_task              # noqa: E402, F401

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """URL만으로 마이그레이션 SQL을 생성한다 (DB 연결 불필요)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """실제 DB에 연결해 마이그레이션을 적용한다."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
