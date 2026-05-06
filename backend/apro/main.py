import os
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI
from dotenv import load_dotenv

from database import SessionLocal, init_db
from graph.builder import build_graph
from routers.parking import router as parking_router

load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """앱 시작/종료 시 처리"""
    # 1. DB 초기화
    init_db()

    # 2. 그래프 빌드 (builder.py 사용)
    db = SessionLocal()
    try:
        app.state.graph = build_graph(db)
        print("✅ Graph built successfully")
    finally:
        db.close()

    yield  # 앱 실행

    # 앱 종료 시 정리 (필요 시)
    print("🛑 Shutting down...")

# FastAPI 앱 생성
app = FastAPI(
    title="apro Backend",
    lifespan=lifespan
)

# Redis 연결 (global)
r = redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379"))

# Router 등록
app.include_router(parking_router)

# Health Check
@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "graph_loaded": hasattr(app.state, "graph"),
        "redis_connected": r.ping()
    }

@app.get("/")
async def root():
    return {"message": "apro Backend is running"}