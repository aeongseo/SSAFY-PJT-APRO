import os
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI, Request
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

    # 2. 그래프 빌드
    db = SessionLocal()
    try:
        app.state.graph = build_graph(db)
        print("✅ Graph built successfully")
    finally:
        db.close()

    # 3. Redis 연결
    app.state.redis = redis.from_url(os.getenv("REDIS_URL", "redis://redis:6379"))

    yield  # 앱 실행

    print("🛑 Shutting down...")

# FastAPI 앱 생성
app = FastAPI(
    title="apro Backend",
    lifespan=lifespan
)

# Router 등록
app.include_router(parking_router)


# Health Check
@app.get("/health")
async def health(request: Request):
    return {
        "status": "healthy",
        "graph_loaded": hasattr(request.app.state, "graph"),
        "redis_connected": request.app.state.redis.ping(),
    }

@app.get("/")
async def root():
    return {"message": "apro Backend is running"}