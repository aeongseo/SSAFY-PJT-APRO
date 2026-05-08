import asyncio
import os
from contextlib import asynccontextmanager

import aiomqtt
import redis
from fastapi import FastAPI, Request
from dotenv import load_dotenv

from database import SessionLocal, init_db
from graph.builder import build_graph
from routers.parking import router as parking_router
from services.dispatcher import dispatch_loop
from services.task_queue import RobotQueueManager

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

    # 4. 로봇별 우선순위 큐 초기화
    # asyncio.Lock을 내부에서 사용하므로 이벤트 루프가 실행 중인 이 시점에 생성한다.
    app.state.robot_queue_manager = RobotQueueManager()

    # 4. MQTT 클라이언트 연결
    # headerId는 로봇별로 단조 증가하므로 프로세스 단위로 메모리에서 관리한다.
    # 프로세스 재시작 시 0으로 초기화해도 VDA5050 규칙상 허용된다.
    # 형식: {robot_code: last_used_header_id}  (첫 발행 전까지 키 없음 → -1로 fallback)
    app.state.header_ids = {}

    broker_host = os.getenv("MQTT_BROKER_HOST", "mosquitto")
    broker_port  = int(os.getenv("MQTT_BROKER_PORT", "1883"))

    # async with 블록 전체가 앱 실행 구간이므로 MQTT 연결이 유지된다.
    async with aiomqtt.Client(broker_host, port=broker_port) as mqtt_client:
        app.state.mqtt = mqtt_client
        print(f"✅ MQTT broker connected ({broker_host}:{broker_port})")

        # 5. dispatcher 백그라운드 루프 시작
        dispatcher_task = asyncio.create_task(
            dispatch_loop(app, app.state.robot_queue_manager)
        )
        print("✅ Dispatcher loop started")

        yield  # 앱 실행

        # 앱 종료 시 dispatcher를 정상 종료한다.
        dispatcher_task.cancel()
        try:
            await dispatcher_task
        except asyncio.CancelledError:
            pass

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