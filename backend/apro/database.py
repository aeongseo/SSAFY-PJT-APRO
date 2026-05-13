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

# robot_location_log retention 기간 (일). 기본 30일.
# 운영/스테이징/로컬에서 다른 값을 쓰려면 env로 덮어쓴다.
LOCATION_LOG_RETENTION_DAYS = int(os.getenv("LOCATION_LOG_RETENTION_DAYS", "30"))

# robot_status_log retention 기간 (일). 기본 90일.
# 위치 로그보다 행 증가 속도가 훨씬 느려 더 길게 보관한다.
STATUS_LOG_RETENTION_DAYS = int(os.getenv("STATUS_LOG_RETENTION_DAYS", "90"))

def init_db():
    """테이블 생성 (초기화 시 사용).

    일반 테이블은 SQLAlchemy create_all로 생성하고,
    robot_location_log는 TimescaleDB hypertable로 변환한다.
    create_hypertable은 멱등성을 위해 if_not_exists=TRUE 옵션을 사용한다.
    """
    Base.metadata.create_all(bind=engine)

    with engine.begin() as conn:
        # TimescaleDB 확장 활성화.
        # docker-compose 이미지(timescale/timescaledb-ha:pg16)에는 확장이 포함되어 있다.
        # 표준 PostgreSQL 환경에서는 이 단계가 실패하므로 동일하게 로그 후 raise 한다.
        try:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb"))
        except Exception:
            logger.exception("[init_db] CREATE EXTENSION timescaledb 실패")
            raise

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

        # retention 정책 등록.
        # N일 이전 chunk를 백그라운드 worker가 자동 DROP 한다.
        # 정책이 이미 있으면 if_not_exists=TRUE 로 인해 NOTICE 만 발생하고 통과한다.
        # INTERVAL 키워드는 SQL 문법상 리터럴이라 바인드 파라미터로 직접 받을 수 없어
        # make_interval(days => :days) 를 사용한다.
        try:
            conn.execute(
                text(
                    "SELECT add_retention_policy("
                    "'robot_location_log', "
                    "make_interval(days => :days), "
                    "if_not_exists => TRUE)"
                ),
                {"days": LOCATION_LOG_RETENTION_DAYS},
            )
        except Exception:
            logger.exception("[init_db] add_retention_policy 실패")
            raise

        # robot_status_log 도 동일 패턴으로 hypertable + retention.
        try:
            conn.execute(
                text(
                    "SELECT create_hypertable("
                    "'robot_status_log', 'time', "
                    "if_not_exists => TRUE)"
                )
            )
        except Exception:
            logger.exception("[init_db] create_hypertable(robot_status_log) 실패")
            raise

        try:
            conn.execute(
                text(
                    "SELECT add_retention_policy("
                    "'robot_status_log', "
                    "make_interval(days => :days), "
                    "if_not_exists => TRUE)"
                ),
                {"days": STATUS_LOG_RETENTION_DAYS},
            )
        except Exception:
            logger.exception("[init_db] add_retention_policy(robot_status_log) 실패")
            raise

        # 부트스트랩 INSERT — 시계열 테이블이 처음 만들어졌거나 기존 환경에 동기화가 끊겼을 때
        # 현재 robot.status 를 한 행씩 적재해 /history 응답이 최소 1건은 보장되도록 한다.
        # ON CONFLICT DO NOTHING 으로 이미 같은 시각의 행이 있으면 silent 통과.
        # (현재 시각으로 들어가므로 일반 운영 중 INSERT 와 시간 충돌은 거의 없음.)
        try:
            conn.execute(
                text(
                    """
                    INSERT INTO robot_status_log (time, robot_id, status, task_id)
                    SELECT now(), id, status::text, NULL
                    FROM robot
                    ON CONFLICT (time, robot_id) DO NOTHING
                    """
                )
            )
        except Exception:
            logger.exception("[init_db] robot_status_log 부트스트랩 INSERT 실패")
            # 실패해도 앱은 기동돼야 한다 (history 가 비어있는 것 정도는 허용).
            # raise 하지 않고 경고만 남김.

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()