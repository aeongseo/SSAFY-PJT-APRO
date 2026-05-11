import logging
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

from models.base import Base

logger = logging.getLogger(__name__)

load_dotenv()

# DATABASE_URL 직접 사용 (docker-compose 환경에 최적화)
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    # fallback: 개별 변수로 URL 조합
    db_user = os.getenv("POSTGRES_USER", "apro")
    db_pass = os.getenv("POSTGRES_PASSWORD", "apro1234")
    db_name = os.getenv("POSTGRES_DB", "apro")
    db_host = os.getenv("POSTGRES_HOST", "postgres")   # docker-compose에서 사용하는 hostname
    DATABASE_URL = f"postgresql+psycopg2://{db_user}:{db_pass}@{db_host}:5432/{db_name}"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

def init_db():
    """테이블 생성 (초기화 시 사용).

    일반 테이블은 SQLAlchemy create_all로 생성하고,
    robot_location_log는 TimescaleDB hypertable로 변환한다.
    create_hypertable은 멱등성을 위해 if_not_exists=TRUE 옵션을 사용한다.
    """
    Base.metadata.create_all(bind=engine)

    with engine.begin() as conn:
        # TimescaleDB 확장은 docker-compose 이미지(timescale/timescaledb-ha:pg16)에 포함되어 있다.
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))

        # robot_location_log 를 hypertable 로 변환한다.
        # 이미 hypertable 이면 if_not_exists=TRUE 로 인해 NOTICE 만 발생하고 통과한다.
        try:
            conn.execute(
                text(
                    "SELECT create_hypertable("
                    "'robot_location_log', 'time', "
                    "if_not_exists => TRUE)"
                )
            )
        except Exception:
            logger.exception("[init_db] create_hypertable 실패")
            raise

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()