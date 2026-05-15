"""HTTP 통합 — 어드민 인증 흐름 (INFRA-289).

검증 범위:
  - /auth/login 정상 / 실패 (잘못된 비번, 잘못된 ID) 모두 표준 응답 스키마
  - /auth/me 토큰 없음 → 401
  - /auth/me 유효 토큰 → 200 + username/role
  - /auth/me 위변조 토큰 → 401
"""
import pytest


@pytest.mark.asyncio
async def test_login_success(client):
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "admin", "password": "secret-test"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["expires_at"]


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401_with_standard_schema(client):
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "admin", "password": "wrong"},
    )
    assert resp.status_code == 401
    body = resp.json()
    # INFRA-289 전역 핸들러: {code, message, request_id}
    assert body["code"] == "http_401"
    assert "message" in body
    assert body["request_id"]


@pytest.mark.asyncio
async def test_login_wrong_username_returns_401(client):
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "notadmin", "password": "secret-test"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_missing_form_returns_422_with_validation_schema(client):
    resp = await client.post("/api/v1/auth/login", data={})
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == "validation_error"
    assert isinstance(body["errors"], list)
    assert body["request_id"]


@pytest.mark.asyncio
async def test_me_without_token_returns_401(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_with_valid_token_returns_principal(client, admin_token):
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "admin"
    assert body["role"] == "admin"


@pytest.mark.asyncio
async def test_me_with_tampered_token_returns_401(client, admin_token):
    # 잘못된 키로 재서명 → 시그니처 검증 실패 보장.
    # (이전엔 마지막 1글자만 토글했는데 base64url 마지막 문자의 하위 2비트는
    #  패딩이라 실제 시그니처 바이트가 동일해질 수 있어 flaky 했다.)
    import jwt as _jwt
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    tampered = _jwt.encode(
        {
            "sub": "admin",
            "role": "admin",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        "different-key",
        algorithm="HS256",
    )
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tampered}"},
    )
    assert resp.status_code == 401
