"""HTTP 통합 — 전역 예외 핸들러 응답 스키마 (INFRA-289).

main.py 의 @app.exception_handler(...) 가 다음 표준 스키마를 강제하는지 검증.

  {"code": <식별자>, "message": <사용자용>, "request_id": <correlation id>}

특히 의도되지 않은 RuntimeError 가 500 으로 마스킹되며 내부 traceback 이
응답 본문에 노출되지 않는지 확인한다.
"""
import pytest


@pytest.fixture
def app_with_boom_route(app):
    """테스트 한정 라우트를 등록해 의도된 RuntimeError 를 발생시킨다.

    fixture 끝나면 라우트 제거 — 다른 테스트에 영향 없도록.
    """
    @app.get("/__test/boom")
    def _boom():
        raise RuntimeError("internal-detail-should-not-leak path/to/file.py:42")

    yield app

    # 라우트 제거 — 같은 path 가 두 번 등록되지 않도록.
    app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/__test/boom"]


@pytest.mark.asyncio
async def test_unhandled_exception_returns_standard_500(app_with_boom_route, client):
    resp = await client.get("/__test/boom")
    assert resp.status_code == 500
    body = resp.json()
    # 표준 스키마
    assert body["code"] == "internal_error"
    assert body["message"]
    assert body["request_id"]
    # 내부 정보 누설 차단 — 파일 경로 / 라인 / 원본 RuntimeError 메시지가 응답에 없어야 한다.
    raw = resp.text
    assert "path/to/file.py" not in raw
    assert "internal-detail-should-not-leak" not in raw
    assert "Traceback" not in raw


@pytest.mark.asyncio
async def test_validation_error_returns_422_schema(client):
    """잘못된 body 로 호출 → 422 + validation_error + errors 배열."""
    resp = await client.post("/api/v1/parking/entry", json={"bogus": "field"})
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == "validation_error"
    assert isinstance(body["errors"], list) and body["errors"]
    assert body["request_id"]
