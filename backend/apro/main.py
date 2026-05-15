import asyncio
import os
import sys
from contextlib import asynccontextmanager

# Windows 로컬 개발 환경 호환:
# 기본 ProactorEventLoop 는 add_reader/add_writer 를 구현하지 않아 aiomqtt 같은
# 소켓 기반 비동기 라이브러리가 동작하지 않는다. Selector 정책으로 교체한다.
# 운영 환경(Linux 컨테이너)에는 영향 없음.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import logging

import aiomqtt
import redis
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

from database import SessionLocal, init_db
from graph.builder import build_graph
from mqtt.connection_handler import handle_connection_message
from mqtt.state_handler import handle_state_message
from routers.apriltag import router as apriltag_router
from routers.auth import router as auth_router
from routers.emergency import router as emergency_router
from routers.location import router as location_router
from routers.parking import router as parking_router
from routers.record import router as record_router
from routers.robot import router as robot_router
from routers.slot import router as slot_router
from routers.task import router as task_router
from routers.ws import router as ws_router
from services.broadcast import ConnectionManager
from services.dispatcher import dispatch_loop
from services.logging_config import CorrelationIdMiddleware, configure_logging, get_request_id
from services.robot_service import log_pair_integrity_on_startup
from services.task_queue import RobotQueueManager

logger = logging.getLogger(__name__)

# VDA5050 state 토픽 구독 패턴.
# 형식: uagv/v2/apro/{robot_code}/state
# '+' 는 단일 레벨 와일드카드로 모든 robot_code를 한 번에 구독한다.
_STATE_TOPIC = "uagv/v2/apro/+/state"

# VDA5050 connection 토픽 구독 패턴.
# 형식: uagv/v2/apro/{robot_code}/connection
# 로봇이 브로커에 연결/끊길 때 발행되는 LWT(Last Will and Testament) 메시지를 수신한다.
_CONNECTION_TOPIC = "uagv/v2/apro/+/connection"

# 재연결 대기 시간(초). 연결이 끊길 때마다 이 간격으로 재시도한다.
_RECONNECT_INTERVAL = 5

load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    """앱 시작/종료 시 처리"""
    # 0. 로깅 설정 — production 은 JSON, dev 는 사람 읽기 좋은 텍스트.
    # contextvar 기반 request_id 가 모든 로그에 자동 주입된다.
    configure_logging()

    # 0-1. 인증 설정 사전 검증 (INFRA-295).
    # production 에서 SECRET_KEY / ADMIN_PASSWORD_HASH 가 비어 있거나 포맷이 깨졌으면
    # 첫 로그인까지 기다리지 않고 부팅 시점에 RuntimeError 로 즉시 인지·복구할 수 있게 한다.
    from services.auth import validate_auth_config
    validate_auth_config()

    # 1. DB 초기화
    init_db()

    # 1-1. 시드 데이터 부트스트랩.
    # build_graph(db) 가 apriltag 행 0개면 RuntimeError 를 던지므로 운영 배포 직후
    # 첫 부팅에서 무조건 실패하던 문제가 있었다. seed.py 는 모든 테이블에 대해
    # `existing > 0 → SKIP` 형태로 멱등하게 짜여 있어 매 부팅마다 호출해도 안전하다.
    # 시드 자체가 실패해도 (예: 이미 채워진 상태에서 race) 앱 기동을 막지는 않는다.
    try:
        from seed import seed as _seed_initial_data
        _seed_initial_data()
    except Exception:
        # logger.exception 이 traceback 까지 자동 첨부.
        logger.exception(
            "seed() 실패 — apriltag 가 비어 있으면 build_graph 가 실패할 수 있다"
        )

    # state_handler의 run_in_executor 스레드에서 비동기 MQTT 발행을 스케줄하기 위해
    # 메인 이벤트 루프를 저장한다. lifespan 안은 이미 루프가 실행 중이므로 get_running_loop 사용.
    app.state.loop = asyncio.get_running_loop()

    # 2. 그래프 빌드 + 페어 무결성 점검
    db = SessionLocal()
    try:
        app.state.graph = build_graph(db)
        logger.info("Graph built successfully")

        # 페어 무결성 점검: A.pair_id=B 인데 B.pair_id != A 인 깨진 페어가 있으면 WARNING 로그.
        # DB UNIQUE 제약은 "한 짝 이상" 만 막을 뿐 "상호 참조 여부" 까지는 강제하지 못하므로
        # 부팅 시점에 한 번 검증해 운영자가 즉시 인지할 수 있게 한다. 깨져도 부팅은 차단하지 않는다.
        log_pair_integrity_on_startup(db)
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

    # 5. MQTT 상태 초기화
    # headerId는 로봇별로 단조 증가하므로 프로세스 단위로 메모리에서 관리한다.
    # 프로세스 재시작 시 0으로 초기화해도 VDA5050 규칙상 허용된다.
    # 형식: {robot_code: last_used_header_id}  (첫 발행 전까지 키 없음 → -1로 fallback)
    app.state.header_ids = {}
    app.state.mqtt = None  # 연결 전·재연결 중에는 None

    # 6. MQTT 재연결 루프와 dispatcher를 백그라운드 태스크로 시작한다.
    mqtt_task = asyncio.create_task(_mqtt_loop(app))
    logger.info("MQTT reconnect loop started")

    dispatcher_task = asyncio.create_task(
        dispatch_loop(app, app.state.robot_queue_manager)
    )
    logger.info("Dispatcher loop started")

    yield  # 앱 실행

    # ── Graceful shutdown ─────────────────────────────────────────────────────
    # 두 백그라운드 태스크 (MQTT 재연결 루프, dispatcher) 를 깔끔하게 정리한다.
    # 단순 cancel() 후 await 만 하면 dispatcher 가 진행 중인 DB 트랜잭션이나 MQTT
    # publish 가 도중에 끊겨 메시지 손실이 발생할 수 있다. 다음 순서로 처리:
    #
    #   1) cancel 신호 보냄 → 태스크의 다음 await 지점에서 CancelledError 던짐
    #   2) gather(return_exceptions=True) + 5초 timeout 으로 정리 대기
    #   3) timeout 초과 시 경고 로그만 남기고 종료 (강제 kill 은 docker 가 처리)
    import logging as _logging
    _shutdown_logger = _logging.getLogger(__name__)
    _shutdown_logger.info("Shutting down — gracefully cancelling background tasks...")

    mqtt_task.cancel()
    dispatcher_task.cancel()
    try:
        await asyncio.wait_for(
            asyncio.gather(mqtt_task, dispatcher_task, return_exceptions=True),
            timeout=5.0,
        )
        _shutdown_logger.info("Background tasks cleaned up.")
    except asyncio.TimeoutError:
        _shutdown_logger.warning(
            "Background tasks did not finish within 5s — proceeding with shutdown."
        )

# FastAPI 앱 생성
app = FastAPI(
    title="apro Backend",
    lifespan=lifespan
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# 운영에서는 동일 origin (nginx reverse proxy) 으로 트래픽이 들어오므로 CORS 가 무관
# 하지만, dev 환경 (vite localhost:5173 → backend localhost:8000) / 추후 외부 도메인의
# 어드민 SPA 통합 등을 대비해 허용 origin 을 env 로 관리한다.
#
# CORS_ORIGINS 환경 변수 형식: "https://k14a109.p.ssafy.io,http://localhost:5173"
# 비워두면 빈 리스트 → 어떤 cross-origin 요청도 차단.
_cors_origins_raw = os.getenv("CORS_ORIGINS", "")
_cors_origins = [o.strip() for o in _cors_origins_raw.split(",") if o.strip()]
# allow_headers 를 ["*"] 로 두면 allow_credentials=True 조합에서 Chromium 이 와일드카드를
# 무시하고 preflight 가 실패한다. 실제로 FE 가 사용하는 헤더만 명시 (INFRA-289).
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "X-Request-ID",
    ],
    expose_headers=["X-Request-ID"],
)


# ── 전역 예외 핸들러 (INFRA-289) ──────────────────────────────────────────────
# 라우터에서 raise 한 예외가 외부로 나갈 때 응답 본문에 내부 정보(스택트레이스, 파일 경로,
# SQL 단편) 가 노출되는 일을 방지한다. 모든 응답은 다음 표준 스키마.
#
#   {"code": <소문자 식별자>, "message": <사용자용 메시지>, "request_id": <correlation id>}
#
# HTTPException 은 의도된 4xx 응답이므로 detail 을 그대로 통과시키되 스키마는 통일.
# RequestValidationError 는 422 + Pydantic 메시지 노출 허용 (개발 편의).
# 그 외 예외는 500 + 일반 메시지로 마스킹하고 서버 로그에만 traceback 남긴다.


def _error_response(
    status_code: int, code: str, message: str, headers: dict | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message, "request_id": get_request_id() or "-"},
        headers=headers,
    )


@app.exception_handler(HTTPException)
async def _http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    # detail 이 dict 면 그대로, 아니면 string 으로 단일화.
    msg = exc.detail if isinstance(exc.detail, str) else "요청을 처리할 수 없습니다."
    code = f"http_{exc.status_code}"
    # WWW-Authenticate 등 라우터가 지정한 헤더(특히 401 응답) 는 그대로 전파한다.
    return _error_response(exc.status_code, code, msg, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def _validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # 422 응답 본문에 어떤 필드가 어떤 사유로 실패했는지 그대로 노출 (개발/디버깅 편의).
    # 운영 노출 우려 있으면 향후 errors 키 제거 가능.
    return JSONResponse(
        status_code=422,
        content={
            "code": "validation_error",
            "message": "요청 파라미터가 올바르지 않습니다.",
            "errors": exc.errors(),
            "request_id": get_request_id() or "-",
        },
    )


@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # 의도되지 않은 5xx — 외부에는 일반화된 메시지만, 서버 로그엔 full traceback.
    logger.exception("[unhandled] %s %s: %s", request.method, request.url.path, exc)
    return _error_response(500, "internal_error", "서버 내부 오류가 발생했습니다.")

# ── 요청 correlation ID ───────────────────────────────────────────────────────
# 모든 요청에 X-Request-ID 헤더를 발급/전파하고 contextvar 에 저장해
# 동일 요청에서 발생한 모든 로그 레코드에 같은 id 가 attach 된다.
app.add_middleware(CorrelationIdMiddleware)

# Router 등록
app.include_router(auth_router)
app.include_router(parking_router)
app.include_router(record_router)
app.include_router(slot_router)
app.include_router(robot_router)
app.include_router(task_router)
app.include_router(location_router)
app.include_router(apriltag_router)
app.include_router(emergency_router)
app.include_router(ws_router)


# ── Health Check (INFRA-293) ────────────────────────────────────────────────
# 두 갈래 분리:
#   GET /health           — nginx 정적 "healthy\n" 200 (Jenkins post-deploy / uptime).
#                            backend 까지 안 옴. 본 핸들러는 docker compose healthcheck 처럼
#                            backend 컨테이너 안에서 직접 호출하는 경우만 사용된다.
#   GET /api/v1/health    — 외부 노출 (nginx /api/ catchall 경유). 의존성별 상세 상태.
# 응답은 항상 200 (개별 의존성이 down 이어도 backend 자체는 살아 있음을 알리는 게 1차 목적).
# status 종합값은 의존성 중 하나라도 down 이면 "degraded", 모두 OK 면 "healthy".
@app.get("/health")
@app.get("/api/v1/health")
async def health(request: Request):
    state = request.app.state

    # Redis — ping 한 번 호출. 실패하면 False.
    redis_ok = False
    try:
        redis_ok = bool(state.redis.ping())
    except Exception:
        logger.warning("[health] redis ping 실패", exc_info=True)

    # MQTT — connect 루프 상태. 백그라운드 재연결 중이면 None.
    mqtt_ok = getattr(state, "mqtt", None) is not None

    # Graph — lifespan 에서 build_graph 가 정상 완료됐다면 채워져 있다.
    graph_ok = hasattr(state, "graph")

    # DB — 가벼운 SELECT 1 (init_db / seed 가 통과한 뒤 이 핸들러가 실행되므로 보통 True).
    db_ok = False
    try:
        from database import engine
        from sqlalchemy import text

        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        logger.warning("[health] DB SELECT 1 실패", exc_info=True)

    all_ok = redis_ok and mqtt_ok and graph_ok and db_ok
    return {
        "status": "healthy" if all_ok else "degraded",
        "graph_loaded": graph_ok,
        "redis_connected": redis_ok,
        "mqtt_connected": mqtt_ok,
        "db_connected": db_ok,
    }

@app.get("/")
async def root():
    return {"message": "apro Backend is running"}


# ── MQTT 재연결 루프 ───────────────────────────────────────────────────────────

async def _mqtt_loop(app: FastAPI) -> None:
    """
    MQTT 브로커 연결·재연결을 담당하는 백그라운드 루프.

    연결이 끊기면 app.state.mqtt 를 None 으로 초기화한 뒤
    _RECONNECT_INTERVAL 초 후 재연결을 시도한다.
    재연결 시 구독과 메시지 리스너도 함께 재시작한다.
    앱 종료(CancelledError) 시에는 루프를 빠져나온다.
    """
    broker_host = os.getenv("MQTT_BROKER_HOST", "mosquitto")
    broker_port  = int(os.getenv("MQTT_BROKER_PORT", "1883"))
    # 운영 mosquitto 가 password_file 인증을 도입한 환경 (INFRA-275) 대응.
    # 둘 다 비어 있으면 익명 연결 (dev 기본). 한 쪽이라도 채워지면 aiomqtt 에 전달.
    mqtt_username = os.getenv("MQTT_USERNAME") or None
    mqtt_password = os.getenv("MQTT_PASSWORD") or None

    while True:
        try:
            async with aiomqtt.Client(
                broker_host,
                port=broker_port,
                username=mqtt_username,
                password=mqtt_password,
            ) as mqtt_client:
                app.state.mqtt = mqtt_client
                auth_label = f"as {mqtt_username}" if mqtt_username else "anonymous"
                logger.info(
                    "MQTT broker connected %s:%d [%s]",
                    broker_host, broker_port, auth_label,
                )

                # state / connection 토픽 구독 등록
                # QoS=1: 메시지가 최소 1회 전달 보장 (로봇 상태·연결 상태 유실 방지)
                await mqtt_client.subscribe(_STATE_TOPIC, qos=1)
                logger.info("Subscribed to %s", _STATE_TOPIC)

                # connection 토픽: 로봇 온/오프라인 판정용 LWT 메시지 수신
                await mqtt_client.subscribe(_CONNECTION_TOPIC, qos=1)
                logger.info("Subscribed to %s", _CONNECTION_TOPIC)

                # 연결이 살아 있는 동안 구독된 모든 토픽 메시지를 처리한다.
                # 브로커 연결이 끊기면 MqttError 가 발생해 except 블록으로 이동한다.
                await _mqtt_listener(app, mqtt_client)

        except aiomqtt.MqttError as e:
            app.state.mqtt = None
            logger.warning(
                "MQTT 연결 끊김: %s — %d초 후 재연결...", e, _RECONNECT_INTERVAL,
            )
            await asyncio.sleep(_RECONNECT_INTERVAL)

        except asyncio.CancelledError:
            app.state.mqtt = None
            raise


# ── MQTT 메시지 리스너 ────────────────────────────────────────────────────────

async def _mqtt_listener(app: FastAPI, mqtt_client: aiomqtt.Client) -> None:
    """
    구독된 모든 토픽(state, connection)의 메시지를 수신하는 백그라운드 루프.

    aiomqtt v2.x 에서 client.messages 는 구독된 모든 토픽의 메시지를
    순서대로 yield 하는 AsyncIterator 이다.
    토픽의 마지막 세그먼트(parts[4])로 핸들러를 분기한다.
    앱 종료 시 CancelledError 가 발생해 루프가 자동으로 멈춘다.
    """
    loop = asyncio.get_running_loop()

    try:
        async for message in mqtt_client.messages:
            topic = str(message.topic)
            parts = topic.split("/")

            # 공통 형식 검증: uagv/v2/apro/{robot_code}/{topic_type}
            # parts = ["uagv", "v2", "apro", "{robot_code}", "{topic_type}"]
            if len(parts) != 5:
                continue

            robot_code = parts[3]
            topic_type = parts[4]   # "state" 또는 "connection"

            if topic_type == "state":
                # handle_state_message 는 동기 SQLAlchemy 세션을 사용하므로
                # run_in_executor 로 스레드 풀에서 실행해 이벤트 루프 블로킹을 방지한다.
                await loop.run_in_executor(
                    None,
                    handle_state_message,
                    app,
                    robot_code,
                    bytes(message.payload),
                )
            elif topic_type == "connection":
                # connection 페이로드(connected=true|false / connectionState)를 파싱해
                # robot.status 를 갱신하고 WebSocket 으로 브로드캐스트한다.
                # 동기 SQLAlchemy 세션을 사용하므로 state 핸들러와 동일하게
                # run_in_executor 로 스레드 풀에서 실행해 이벤트 루프 블로킹을 방지한다.
                await loop.run_in_executor(
                    None,
                    handle_connection_message,
                    app,
                    robot_code,
                    bytes(message.payload),
                )

    except asyncio.CancelledError:
        raise