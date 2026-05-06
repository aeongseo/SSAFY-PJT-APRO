import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

from models.base import Base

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
    """테이블 생성 (초기화 시 사용)"""
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()