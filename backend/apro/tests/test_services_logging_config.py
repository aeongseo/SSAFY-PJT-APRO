"""services.logging_config 단위 테스트 (INFRA-295).

CorrelationIdMiddleware 가 요청마다 X-Request-ID 헤더 발급·전파하는지 + 클라이언트가
보낸 헤더를 그대로 재사용하는지 + contextvar 가 핸들러에서 보이는지 확인한다.
configure_logging 은 production / dev 분기로 JSON / 텍스트 formatter 전환만 검증.
"""
from __future__ import annotations

import logging
import os

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from services import logging_config


# ── configure_logging ───────────────────────────────────────────────────────


def test_configure_logging_production_uses_json_formatter(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    logging_config.configure_logging()

    root = logging.getLogger()
    assert root.handlers, "root logger 에 handler 가 부착되어야 한다"
    handler = root.handlers[0]
    # JsonFormatter 인스턴스 여부
    from pythonjsonlogger.jsonlogger import JsonFormatter

    assert isinstance(handler.formatter, JsonFormatter)


def test_configure_logging_dev_uses_text_formatter(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    logging_config.configure_logging()

    root = logging.getLogger()
    handler = root.handlers[0]
    from pythonjsonlogger.jsonlogger import JsonFormatter

    assert not isinstance(handler.formatter, JsonFormatter)


def test_configure_logging_removes_preexisting_handlers(monkeypatch):
    """uvicorn 등 외부가 미리 붙여둔 핸들러 중복 출력 방지 — 호출 후 1개만 남아야 한다."""
    monkeypatch.setenv("APP_ENV", "development")
    root = logging.getLogger()
    root.addHandler(logging.NullHandler())
    root.addHandler(logging.NullHandler())

    logging_config.configure_logging()

    assert len(root.handlers) == 1


# ── RequestIdFilter ──────────────────────────────────────────────────────────


def test_request_id_filter_injects_dash_when_no_context():
    """contextvar 미설정 상태에서 filter 가 record.request_id='-' 주입."""
    f = logging_config._RequestIdFilter()
    record = logging.LogRecord(
        name="test", level=logging.INFO, pathname=__file__, lineno=1,
        msg="x", args=(), exc_info=None,
    )
    # 새 contextvar 컨텍스트 — 미설정.
    f.filter(record)
    assert record.request_id == "-"


# ── CorrelationIdMiddleware (HTTP) ───────────────────────────────────────────


@pytest.fixture
def app() -> FastAPI:
    a = FastAPI()
    a.add_middleware(logging_config.CorrelationIdMiddleware)

    @a.get("/__test/rid")
    async def _rid():
        # 핸들러 안에서 contextvar 가 읽혀야 한다.
        return {"rid": logging_config.get_request_id()}

    return a


@pytest.mark.asyncio
async def test_middleware_generates_request_id_when_missing(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        resp = await c.get("/__test/rid")
    assert resp.status_code == 200
    rid = resp.json()["rid"]
    assert rid and rid != "-"
    # 응답 헤더에 동일 id 가 실려야 한다.
    assert resp.headers["x-request-id"] == rid


@pytest.mark.asyncio
async def test_middleware_reuses_client_provided_request_id(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        resp = await c.get("/__test/rid", headers={"X-Request-ID": "trace-123"})
    assert resp.json()["rid"] == "trace-123"
    assert resp.headers["x-request-id"] == "trace-123"


@pytest.mark.asyncio
async def test_middleware_resets_contextvar_after_request(app):
    """미들웨어가 contextvar 를 reset 해 다음 요청에 누설되지 않아야 한다."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://t") as c:
        a = await c.get("/__test/rid")
        b = await c.get("/__test/rid")
    # 요청별로 별도 id 가 발급되어야 한다.
    assert a.json()["rid"] != b.json()["rid"]
