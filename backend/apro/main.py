import os
from contextlib import asynccontextmanager

import redis
from fastapi import FastAPI
from dotenv import load_dotenv

from database import SessionLocal
from graph.builder import build_graph

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 앱 시작 시 DB에서 그래프를 빌드하여 app.state에 저장
    db = SessionLocal()
    try:
        app.state.graph = build_graph(db)
    finally:
        db.close()
    yield
    # 앱 종료 시 정리 작업 (필요 시 추가)


app = FastAPI(lifespan=lifespan)
r = redis.from_url(os.getenv("REDIS_URL"))


@app.get("/")
def root():
    return {"message": "Hello FastAPI"}
