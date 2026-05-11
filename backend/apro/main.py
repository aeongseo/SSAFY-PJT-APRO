import asyncio
import os
from contextlib import asynccontextmanager

import aiomqtt
import redis
from fastapi import FastAPI, Request
from dotenv import load_dotenv

from database import SessionLocal, init_db
from graph.builder import build_graph
from mqtt.state_handler import handle_state_message
from routers.apriltag import router as apriltag_router
from routers.location import router as location_router
from routers.parking import router as parking_router
from routers.record import router as record_router
from routers.slot import router as slot_router
from routers.ws import router as ws_router
from services.broadcast import ConnectionManager
from services.dispatcher import dispatch_loop
from services.task_queue import RobotQueueManager

# VDA5050 state 토픽 구독 패턴.
# 형식: uagv/v2/apro/{robot_code}/state
# '+' 는 단일 레벨 와일드카드로 모든 robot_code를 한 번에 구독한다.
_STATE_TOPIC = "uagv/v2/apro/+/state"

load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """앱 시작/종료 시 처리"""
    # 1. DB 초기화
    init_db()

    # state_handler의 run_in_executor 스레드에서 비동기 MQTT 발행을 스케줄하기 위해
    # 메인 이벤트 루프를 저장한다.
    app.state.loop = asyncio.get_event_loop()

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

    # 4-1. WebSocket 브로드캐스트 매니저 초기화.
    # 내부에서 asyncio.Lock을 사용하므로 이벤트 루프 실행 중에 생성한다.
    app.state.broadcast = ConnectionManager()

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

        # 5. state 토픽 구독 등록
        # 브로커에게 uagv/v2/+/state 패턴의 메시지를 이 클라이언트로 전달하도록 요청한다.
        # QoS=1: 메시지가 최소 1회 전달 보장 (로봇 상태 유실 방지)
        await mqtt_client.subscribe(_STATE_TOPIC, qos=1)
        print(f"✅ Subscribed to {_STATE_TOPIC}")

        # 6. dispatcher 백그라운드 루프 시작
        dispatcher_task = asyncio.create_task(
            dispatch_loop(app, app.state.robot_queue_manager)
        )
        print("✅ Dispatcher loop started")

        # 7. state 리스너 백그라운드 루프 시작
        # 구독한 토픽으로 수신되는 메시지를 비동기로 처리한다.
        listener_task = asyncio.create_task(
            _state_listener(app, mqtt_client)
        )
        print("✅ State listener started")

        yield  # 앱 실행

        # 앱 종료 시 두 태스크를 모두 정상 종료한다.
        dispatcher_task.cancel()
        listener_task.cancel()
        try:
            await dispatcher_task
        except asyncio.CancelledError:
            pass
        try:
            await listener_task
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
app.include_router(record_router)
app.include_router(slot_router)
app.include_router(location_router)
app.include_router(apriltag_router)
app.include_router(ws_router)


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


# ── MQTT state 리스너 ──────────────────────────────────────────────────────────

async def _state_listener(app: FastAPI, mqtt_client: aiomqtt.Client) -> None:
    """
    uagv/v2/+/state 토픽 메시지를 수신하는 백그라운드 루프.

    aiomqtt v2.x 에서 client.messages 는 구독된 모든 토픽의 메시지를
    순서대로 yield 하는 AsyncIterator 이다.
    앱 종료 시 CancelledError 가 발생해 루프가 자동으로 멈춘다.
    """
    loop = asyncio.get_event_loop()

    try:
        async for message in mqtt_client.messages:
            topic = str(message.topic)
            parts = topic.split("/")

            # uagv/v2/apro/{robot_code}/state 형식인지 검증한다.
            # parts = ["uagv", "v2", "apro", "{robot_code}", "state"]
            if len(parts) != 5 or parts[4] != "state":
                continue

            robot_code = parts[3]

            # handle_state_message 는 동기 SQLAlchemy 세션을 사용하므로
            # run_in_executor 로 스레드 풀에서 실행해 이벤트 루프 블로킹을 방지한다.
            await loop.run_in_executor(
                None,
                handle_state_message,
                app,
                robot_code,
                bytes(message.payload),
            )
    except asyncio.CancelledError:
        raise