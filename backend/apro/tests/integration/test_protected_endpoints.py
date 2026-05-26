"""HTTP 통합 — 운영자 액션 엔드포인트 인증 강제 (INFRA-289).

INFRA-281 에서 require_admin 으로 보호된 엔드포인트가 실제로 ASGI 스택 전체를
거쳐도 401 을 반환하는지 확인한다. 라우터 구현 변경 시 회귀 안전망 역할.

검증 대상:
  - POST /robots/{id}/estop
  - POST /robots/{id}/resume
  - PATCH /tasks/{id}/cancel
  - PATCH /emergency-logs/{id}/resolved

실제 200 경로는 DB / MQTT / 로봇 상태 등 의존성이 많아 본 통합 테스트에서는
다루지 않는다 (단위 테스트가 mock 으로 커버 중).
"""
import pytest


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST",  "/api/v1/robots/1/estop"),
        ("POST",  "/api/v1/robots/1/resume"),
        ("PATCH", "/api/v1/tasks/1/cancel"),
        ("PATCH", "/api/v1/emergency-logs/1/resolved"),
    ],
)
@pytest.mark.asyncio
async def test_protected_endpoint_without_token_returns_401(client, method, path):
    resp = await client.request(method, path)
    assert resp.status_code == 401
    # 표준 응답 스키마 + WWW-Authenticate 헤더
    body = resp.json()
    assert body["code"] == "http_401"
    assert body["request_id"]
    assert "Bearer" in resp.headers.get("www-authenticate", "")


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST",  "/api/v1/robots/1/estop"),
        ("PATCH", "/api/v1/tasks/1/cancel"),
    ],
)
@pytest.mark.asyncio
async def test_protected_endpoint_with_invalid_bearer_returns_401(client, method, path):
    resp = await client.request(
        method, path, headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_public_kiosk_entry_does_not_require_auth(client):
    """키오스크 입차는 무인증 — 인증 헤더 없이도 401 이 아니어야 한다.

    body 유효성 실패로 422 가 나는 건 정상 (인증과 무관). 401 만 아니면 통과.
    """
    resp = await client.post("/api/v1/parking/entry", json={})
    assert resp.status_code != 401


# ── INFRA-292: 어드민 GET 보호 회귀 ─────────────────────────────────────────
@pytest.mark.parametrize(
    "path",
    [
        # 어드민 전용 GET — 차량 번호판 / 로봇 위치 / 긴급 로그 등 운영 정보
        "/api/v1/parking/records",
        "/api/v1/parking/records/1",
        "/api/v1/slots/1",
        "/api/v1/robots",
        "/api/v1/robots/1",
        "/api/v1/robots/1/history",
        "/api/v1/robots/1/location/latest",
        "/api/v1/robots/1/location/history",
        "/api/v1/tasks",
        "/api/v1/tasks/1",
        "/api/v1/emergency-logs",
        "/api/v1/apriltags",
    ],
)
@pytest.mark.asyncio
async def test_admin_get_without_token_returns_401(client, path):
    resp = await client.get(path)
    assert resp.status_code == 401, f"{path} should be admin-protected"
    body = resp.json()
    assert body["code"] == "http_401"


@pytest.mark.asyncio
async def test_kiosk_slot_list_remains_public(client):
    """GET /slots — 키오스크 빈자리 표시용 public (INFRA-292).

    DB / state mock 으로 인해 500 이 나올 수 있지만 401 만 아니면 통과.
    """
    resp = await client.get("/api/v1/slots")
    assert resp.status_code != 401
