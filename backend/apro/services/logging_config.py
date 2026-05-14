"""구조화 JSON 로깅 + 요청 correlation ID 미들웨어 (INFRA-279).

운영에서는 ELK 같은 로그 수집 시스템에 JSON 으로 흘려야 추적·필터링이 쉽다.
dev 에서는 그냥 사람이 읽기 좋은 텍스트로 충분하지만, 동일 코드 경로에서
formatter 만 바꿔 끼울 수 있도록 한 곳에 설정을 모은다.

사용:
    main.py 의 lifespan 진입 직후 `configure_logging()` 1회 호출.
    `app.add_middleware(CorrelationIdMiddleware)` 로 request_id 주입.

로그 메시지 안에 request_id 가 자동으로 들어가지 않더라도 contextvar 기반이라
같은 요청에서 발생한 모든 로그 레코드에 같은 id 가 attach 된다.
"""
from __future__ import annotations

import logging
import os
import sys
import uuid
from contextvars import ContextVar

from pythonjsonlogger import jsonlogger
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


# 요청 단위 correlation ID 를 보관하는 contextvar.
# 비동기 핸들러 / 백그라운드 태스크에서도 같은 요청 컨텍스트면 동일 id 가 보인다.
_request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)


def get_request_id() -> str | None:
    """현재 요청 컨텍스트의 ID — 핸들러에서 직접 참조하고 싶을 때 사용."""
    return _request_id_var.get()


class _RequestIdFilter(logging.Filter):
    """로그 레코드마다 contextvar 의 request_id 를 attribute 로 주입한다."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_var.get() or "-"
        return True


def configure_logging() -> None:
    """루트 logger 를 JSON formatter + request_id filter 로 설정한다.

    - APP_ENV=production : JSON 한 줄 = 한 레코드
    - 그 외 (dev)        : 사람 읽기 좋은 텍스트
    """
    app_env = os.getenv("APP_ENV", "development")
    level_name = os.getenv("LOG_LEVEL", "INFO" if app_env == "production" else "DEBUG")
    level = getattr(logging, level_name.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(_RequestIdFilter())

    if app_env == "production":
        # ELK / CloudWatch / Loki 등 어디로 흘려도 파싱 쉽도록 JSON.
        formatter = jsonlogger.JsonFormatter(
            "%(asctime)s %(name)s %(levelname)s %(request_id)s %(message)s",
            rename_fields={"asctime": "ts", "levelname": "level"},
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-7s | %(name)s | rid=%(request_id)s | %(message)s",
            datefmt="%H:%M:%S",
        )
    handler.setFormatter(formatter)

    root = logging.getLogger()
    # 기존 핸들러 제거 — uvicorn 이 default handler 를 미리 붙여 둔 경우 중복 출력 방지.
    for h in list(root.handlers):
        root.removeHandler(h)
    root.addHandler(handler)
    root.setLevel(level)

    # uvicorn 의 access / error 로거도 같은 핸들러를 쓰도록 propagate=True.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers = []
        lg.propagate = True


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """요청마다 고유 request_id 를 발급 / 헤더로 받아 contextvar 에 저장한다.

    클라이언트가 `X-Request-ID` 헤더를 보내면 그 값을 사용 (분산 추적 호환).
    응답 헤더에도 같은 id 를 실어 디버깅·로그 매칭에 활용.
    """

    HEADER_NAME = "X-Request-ID"

    async def dispatch(self, request: Request, call_next) -> Response:
        rid = request.headers.get(self.HEADER_NAME) or uuid.uuid4().hex[:16]
        token = _request_id_var.set(rid)
        try:
            response = await call_next(request)
        finally:
            _request_id_var.reset(token)
        response.headers[self.HEADER_NAME] = rid
        return response
