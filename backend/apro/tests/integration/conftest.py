"""HTTP 통합 테스트용 공용 픽스처 (INFRA-289).

기존 단위 테스트(tests/test_*.py) 는 라우터 함수를 직접 호출해 MagicMock 으로
DB 만 끊는 형태라, 미들웨어 / 예외 핸들러 / 인증 흐름 / CORS 헤더 같이 ASGI
스택 전체를 거쳐야 검증되는 동작은 검사하지 못한다.

본 모듈은 httpx.AsyncClient + ASGITransport 로 실제 라우팅을 거쳐 응답을
받아오는 형태의 통합 테스트 인프라를 제공한다.

설계 메모:
  - 운영 main.py 의 app 을 그대로 import 한다 (router 등록·미들웨어·예외 핸들러
    그대로 검증 가능).
  - DB / MQTT / Redis / Graph 등 외부 의존은 app.state mock + dependency_overrides
    로 끊는다.
  - lifespan 은 의도적으로 실행하지 않는다 — postgres 없이도 부팅 가능.
"""
from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# ── ENV 사전 세팅 ────────────────────────────────────────────────────────────
# main.py / database.py 모듈이 import 시점에 os.getenv 를 읽으므로 import 이전에
# 안정값을 박아둔다. setdefault 라서 외부에서 의도적으로 override 한 값은 보존.
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("SECRET_KEY", "integration-test-key")
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "secret-test")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("JWT_EXPIRE_MINUTES", "60")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")
# DB 는 실제로 접속하지 않지만 module import 시점에 URL 이 필요.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg2://test:test@127.0.0.1:5432/test_apro",
)
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6379")
os.environ.setdefault("MQTT_BROKER_HOST", "127.0.0.1")


@pytest.fixture
def app():
    """운영 app 을 import 하고 lifespan 이 채워줄 상태값을 mock 으로 보충한다.

    lifespan 은 호출하지 않는다. 라우터가 request.app.state.* 를 참조하는
    경우만 MagicMock 으로 채워 두면 ASGI 라우팅은 정상 동작한다.
    """
    from main import app as fastapi_app

    fastapi_app.state.graph = MagicMock()
    fastapi_app.state.redis = MagicMock()
    fastapi_app.state.broadcast = MagicMock()
    fastapi_app.state.robot_queue_manager = MagicMock()
    fastapi_app.state.mqtt = None
    fastapi_app.state.header_ids = {}

    yield fastapi_app

    # dependency_overrides 가 테스트 간 누수되지 않도록 정리.
    fastapi_app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def client(app):
    """ASGITransport 로 lifespan 미실행 HTTP 클라이언트.

    raise_app_exceptions=False : 전역 예외 핸들러가 catch 한 500 도 정상 응답으로
    돌려받기 위해 필요. 기본값(True)이면 httpx 가 raw exception 을 재전파해
    테스트에서 응답 본문을 검증할 수 없다.
    """
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


@pytest.fixture
def admin_token():
    """유효한 admin JWT — Authorization 헤더 직접 만들 때 사용."""
    from services import auth as auth_module

    token, _ = auth_module.create_access_token("admin")
    return token
